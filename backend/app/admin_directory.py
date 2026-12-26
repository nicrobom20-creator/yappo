"""Owner-only registration feed, shared by Telegram and the admin Mini App."""
from datetime import timedelta

from pydantic import BaseModel, Field
from sqlalchemy import false, func, or_, select
from sqlalchemy.orm import Session, load_only

from app.admin_service import Access, identity, require_owner
from app.analytics import lesson_ids, registered, telegram_account
from app.clock import naive_utc
from app.content import LANGUAGES
from app.models import Progress, User
from app.services import ServiceError

SEGMENTS = {
    "all": "Все", "today": "Новые сегодня", "week": "Новые за 7 дней",
    "named": "С @ником", "unnamed": "Без @ника", "email": "Только почта",
    "active": "Учились за сутки", "newbie": "Без уроков", "learned": "Прошли урок",
    "onboarded": "Заполнили профиль", "premium": "Premium", "ending": "Истекает за 7 дней",
}


class DirectoryIn(BaseModel):
    q: str = Field("", max_length=255)
    segment: str = Field("all", max_length=20)
    language: str = Field("", max_length=8)
    before: int = Field(0, ge=0, le=2147483647)
    after: int = Field(0, ge=0, le=2147483647)


def _segment(key, now):
    if key in ("learned", "newbie"):
        learned = select(Progress.id).where(Progress.user_id == User.id, Progress.node_id.in_(lesson_ids())).exists()
        return learned if key == "learned" else ~learned
    has_name = func.coalesce(User.username, "") != ""
    return {
        "all": True,
        "today": User.created_at >= now.replace(hour=0, minute=0, second=0, microsecond=0),
        "week": User.created_at >= now - timedelta(days=7),
        "named": telegram_account() & has_name,
        "unnamed": telegram_account() & ~has_name,
        "email": ~telegram_account(),
        "active": User.last_study_at.between(now - timedelta(days=1), now),
        "onboarded": User.onboarded.is_(True),
        "premium": User.premium_until > now,
        "ending": (User.premium_until > now) & (User.premium_until <= now + timedelta(days=7)),
    }[key]


def _match(session, raw):
    if "\x00" in raw or raw == "@":
        return false()
    if raw.isascii() and raw.isdigit():
        number = int(raw)
        if not 0 < number < 2**63:
            return false()
        return or_(User.id == number, telegram_account() & (User.telegram_id == number))
    if raw.upper().startswith("YP-"):
        return User.public_id.startswith(raw.upper(), autoescape=True)
    if "@" in raw[1:]:
        return func.lower(User.email) == raw.lower()
    name = raw.removeprefix("@").lower()
    handle = telegram_account() & func.lower(User.username).contains(name, autoescape=True)
    if raw.startswith("@"):
        return handle
    # SQLite's built-in lower() only folds ASCII. Production uses Postgres.
    if session.get_bind().dialect.name == "sqlite":
        session.connection().connection.driver_connection.create_function(
            "directory_lower", 1, lambda s: (s or "").lower(), deterministic=True)
        first = func.directory_lower(User.first_name)
    else:
        first = func.lower(User.first_name)
    return or_(handle, first.contains(name, autoescape=True))


def directory(session: Session, access: Access, filters: DirectoryIn, *, limit=12) -> dict:
    require_owner(access)
    if (filters.segment not in SEGMENTS or (filters.before and filters.after)
            or (filters.language and filters.language not in LANGUAGES)):
        raise ServiceError(400, "Проверь фильтры списка")
    now = naive_utc()
    where = [registered(), _segment(filters.segment, now)]
    if filters.q.strip():
        where.append(_match(session, filters.q.strip()))
    if filters.language:
        where.append(User.language == filters.language)
    total = session.scalar(select(func.count(User.id)).where(*where))
    stmt = select(User).options(load_only(
        User.id, User.public_id, User.telegram_id, User.username, User.first_name, User.xp, User.streak,
        User.language, User.onboarded, User.created_at, User.last_study_at, User.premium_until,
    )).where(*where)
    if filters.after:
        stmt = stmt.where(User.id > filters.after).order_by(User.id)
    else:
        if filters.before:
            stmt = stmt.where(User.id < filters.before)
        stmt = stmt.order_by(User.id.desc())
    rows = session.scalars(stmt.limit(limit + 1)).all()
    more = len(rows) > limit
    items = rows[:limit]
    if filters.after:
        items.reverse()
    newer = more if filters.after else bool(filters.before)
    older = True if filters.after else more
    return {"users": [identity(item, now, registered_only=True) for item in items], "total": total,
            "before": items[-1].id if older and items else 0,
            "after": items[0].id if newer and items else 0}
