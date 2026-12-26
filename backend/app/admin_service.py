"""Private admin access: owner, invited admins, and the actions they may take."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.analytics import learning_metrics, registered, revenue, telegram_account
from app.clock import naive_utc
from app.config import get_settings
from app.gamification import level_progress
from app.ids import DEMO_ID_BASE
from app.locking import locked_row
from app.models import Achievement, Admin, AuditEntry, Partner, PartnerAccrual, Payment, Progress, ReferralReward, UsageDay, User, XpEvent
from app.services import ServiceError, is_premium, is_real_telegram


@dataclass
class Access:
    telegram_id: int
    role: str
    can_invite: bool

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


def resolve_admin(session: Session, telegram_id: int) -> Access | None:
    if not telegram_id or not 0 < telegram_id < DEMO_ID_BASE:
        return None
    owner = get_settings().owner_telegram_id
    if owner and telegram_id == owner:
        return Access(telegram_id=telegram_id, role="owner", can_invite=True)
    row = session.scalar(select(Admin).where(Admin.telegram_id == telegram_id))
    if row is None:
        return None
    return Access(telegram_id=telegram_id, role="admin", can_invite=bool(row.can_invite))


def require_owner(access: Access) -> None:
    if not access.is_owner:
        raise ServiceError(403, "Это может только владелец")


def require_invite(access: Access) -> None:
    if not (access.is_owner or access.can_invite):
        raise ServiceError(403, "Нет права приглашать")


def search_users(session: Session, query: str, limit: int = 20) -> list[User]:
    raw = (query or "").strip()
    if not raw or len(raw) > 255 or "\x00" in raw or raw == "@":
        return []
    token = raw[1:] if raw.startswith("@") else raw
    if token.upper().startswith("YP-"):
        stmt = select(User).where(User.public_id == token.upper())
    elif "@" in token:
        stmt = select(User).where(func.lower(User.email) == token.lower())
    elif token.isascii() and token.isdigit():
        number = int(token)
        if not 0 < number < 2**63:
            return []
        stmt = select(User).where(or_(User.id == number, User.telegram_id == number))
    else:
        stmt = select(User).where(telegram_account(), func.lower(User.username) == token.lower())
    return list(session.scalars(stmt.limit(limit)))


def identity(user: User, now: datetime, *, registered_only=False) -> dict:
    telegram = is_real_telegram(user)
    level, _, _ = level_progress(user.xp)
    return {
        "id": user.id,
        "public_id": user.public_id or "",
        "name": user.first_name or "",
        "username": (user.username or "") if telegram else "",
        "telegram_id": user.telegram_id if telegram else None,
        "account": "telegram" if telegram else "email" if registered_only or user.email else "guest",
        "onboarded": user.onboarded,
        "language": user.language,
        "last_study_at": user.last_study_at.isoformat() if user.last_study_at else None,
        "level": level,
        "xp": user.xp,
        "streak": user.streak,
        "premium": is_premium(user, now),
        "premium_until": user.premium_until.isoformat() if user.premium_until else None,
        "created_at": user.created_at.isoformat() if user.created_at else "",
    }


def user_card(session: Session, user: User, *, detailed: bool = False) -> dict:
    payments = session.scalars(
        select(Payment).where(Payment.user_id == user.id).order_by(Payment.id.desc()).limit(12)
    ).all()
    card = {
        **identity(user, naive_utc()),
        "email": user.email or "",
        "payments": [
            {
                "order_id": row.order_id,
                "plan": row.plan,
                "amount": row.amount,
                "status": row.status,
                "currency": row.currency,
                "test": bool(row.is_test),
                "created_at": row.created_at.isoformat() if row.created_at else "",
            }
            for row in payments
        ],
    }
    if detailed:
        from app.admin_profile import profile_facts
        card.update(profile_facts(session, user))
        card.update(coins=user.coins, daily_goal=user.daily_goal, placement_level=user.placement_level,
                    cefr=user.cefr, mascot=user.mascot, reminders_on=user.reminders_on,
                    voice_enabled=bool(user.consent_voice_at))
    return card


def signup_counts(session: Session, now: datetime):
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    def count(condition):
        return func.count(case((condition, 1)))
    return session.execute(select(
        func.count(User.id).label("users"),
        count(User.created_at >= day_start).label("new_today"),
        count(User.created_at >= now - timedelta(days=7)).label("new_7d"),
        count(User.premium_until > now).label("premium"),
        count(User.onboarded.is_(True)).label("onboarded"),
        count(telegram_account()).label("telegram"),
        count(telegram_account() & (func.coalesce(User.username, "") != "")).label("with_username"),
    ).where(registered())).mappings().one()


def stats(session: Session) -> dict:
    now = naive_utc()
    data = signup_counts(session, now)
    languages = session.execute(select(User.language, func.count()).where(registered(), User.language != "")
                                .group_by(User.language).order_by(func.count().desc(), User.language))
    return {
        **data, "languages": dict(languages.all()), "as_of": now.isoformat(),
        **learning_metrics(session, now),
        **revenue(session),
    }


def signups_by_day(session: Session, days: int = 7, now: datetime | None = None) -> list[dict]:
    """One count per calendar day, oldest first, ending today (UTC)."""
    moment = (now or datetime.now(timezone.utc)).replace(tzinfo=None)
    start_today = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    series = []
    span = max(1, min(int(days), 31))
    day = func.date(User.created_at)
    rows = session.execute(select(day, func.count()).where(
        registered(), User.created_at >= start_today - timedelta(days=span - 1),
        User.created_at < start_today + timedelta(days=1)).group_by(day))
    counts = {str(key): amount for key, amount in rows}
    for offset in range(span - 1, -1, -1):
        key = (start_today - timedelta(days=offset)).date().isoformat()
        series.append({"date": key, "count": counts.get(key, 0)})
    return series


def list_subscriptions(session: Session, limit: int = 40) -> list[dict]:
    now = naive_utc()
    rows = session.scalars(
        select(User).where(registered(), User.premium_until.is_not(None)).order_by(User.premium_until.desc()).limit(limit)
    ).all()
    return [
        {
            "id": user.id,
            "public_id": user.public_id or "",
            "name": user.first_name or "",
            "email": user.email or "",
            "username": (user.username or "") if is_real_telegram(user) else "",
            "premium": bool(user.premium_until and user.premium_until > now),
            "premium_until": user.premium_until.isoformat() if user.premium_until else None,
        }
        for user in rows
    ]


def list_payments(session: Session, limit: int = 40) -> list[dict]:
    rows = session.execute(
        select(Payment, User).join(User, User.id == Payment.user_id).order_by(Payment.id.desc()).limit(limit)
    ).all()
    cards = []
    for payment, user in rows:
        cards.append({
            "order_id": payment.order_id,
            "user_id": user.id,
            "public_id": user.public_id or "",
            "email": user.email or "",
            "username": (user.username or "") if is_real_telegram(user) else "",
            "plan": payment.plan,
            "amount": payment.amount,
            "currency": payment.currency,
            "method": payment.method or "rollypay",
            "status": payment.status,
            "test": bool(payment.is_test),
            "created_at": payment.created_at.isoformat() if payment.created_at else "",
        })
    return cards


def grant_premium(session: Session, user: User, days: int, access: Access) -> User:
    require_owner(access)
    user = locked_row(session, User, User.id == user.id)
    if days < 1 or days > 3650:
        raise ServiceError(400, "Срок от 1 до 3650 дней")
    now = naive_utc()
    base = user.premium_until if user.premium_until and user.premium_until > now else now
    user.premium_until = base + timedelta(days=days)
    session.add(AuditEntry(actor=access.telegram_id, action="premium.grant", target=user.id,
                           detail=f"{days} days until {user.premium_until.isoformat()}"))
    return user


def list_admins(session: Session) -> list[dict]:
    owner = get_settings().owner_telegram_id
    rows = session.scalars(select(Admin).order_by(Admin.id)).all()
    people = []
    if owner:
        people.append({"telegram_id": owner, "username": "", "role": "owner", "can_invite": True})
    for row in rows:
        if owner and row.telegram_id == owner:
            continue
        people.append({
            "telegram_id": row.telegram_id,
            "username": row.username or "",
            "role": "admin",
            "can_invite": bool(row.can_invite),
        })
    return people


def add_admin(session: Session, access: Access, telegram_id: int, username: str = "", can_invite: bool = False) -> Admin:
    require_invite(access)
    if not 0 < telegram_id < DEMO_ID_BASE:
        raise ServiceError(400, "Нужен числовой Telegram id")
    owner = get_settings().owner_telegram_id
    if owner and telegram_id == owner:
        raise ServiceError(400, "Владелец уже имеет полный доступ")
    if can_invite and not access.is_owner:
        raise ServiceError(403, "Право приглашать выдаёт только владелец")
    row = session.scalar(select(Admin).where(Admin.telegram_id == telegram_id))
    if row is None:
        row = Admin(telegram_id=telegram_id, username=(username or "")[:64], can_invite=bool(can_invite))
        session.add(row)
    else:
        if username:
            row.username = username[:64]
        if access.is_owner:
            row.can_invite = bool(can_invite)
    session.add(AuditEntry(actor=access.telegram_id, action="admin.set", target=telegram_id, detail=f"invite={row.can_invite}"))
    session.flush()
    return row


def remove_admin(session: Session, access: Access, telegram_id: int) -> None:
    require_owner(access)
    row = session.scalar(select(Admin).where(Admin.telegram_id == telegram_id))
    if row is None:
        raise ServiceError(404, "Такого администратора нет")
    session.add(AuditEntry(actor=access.telegram_id, action="admin.remove", target=telegram_id))
    session.delete(row)


def set_can_invite(session: Session, access: Access, telegram_id: int, allowed: bool) -> Admin:
    require_owner(access)
    row = session.scalar(select(Admin).where(Admin.telegram_id == telegram_id))
    if row is None:
        raise ServiceError(404, "Сначала добавь администратора")
    row.can_invite = bool(allowed)
    session.add(AuditEntry(actor=access.telegram_id, action="admin.set", target=telegram_id, detail=f"invite={row.can_invite}"))
    session.flush()
    return row


def delete_user(session: Session, access: Access, user_id: int) -> None:
    require_owner(access)
    user = locked_row(session, User, User.id == user_id)
    if user is None:
        raise ServiceError(404, "Пользователь не найден")
    owner = get_settings().owner_telegram_id
    if owner and user.telegram_id == owner:
        raise ServiceError(400, "Аккаунт владельца не удаляется")
    if (session.scalar(select(Payment.id).where(or_(Payment.user_id == user_id, Payment.gift_claimed_by == user_id)))
            or session.scalar(select(Partner.id).where(Partner.user_id == user_id))
            or session.scalar(select(PartnerAccrual.id).where(PartnerAccrual.user_id == user_id))
            or session.scalar(select(ReferralReward.id).where(or_(
                ReferralReward.referrer_id == user_id, ReferralReward.referee_id == user_id)))):
        raise ServiceError(409, "У аккаунта есть финансовая история. Удаление недоступно.")
    # Do not silently orphan dependent rows on SQLite or fail at commit on Postgres.
    # Preserve the existing cleanup policy. Future non-cascading dependencies block deletion.
    handled = {Progress.__table__, UsageDay.__table__, XpEvent.__table__, Achievement.__table__}
    blockers = [
        select(fk.parent).where(fk.parent == user_id).exists()
        for table in User.metadata.tables.values() if table not in handled
        for fk in table.foreign_keys if fk.target_fullname == "users.id" and fk.ondelete != "CASCADE"
        and fk.parent is not User.__table__.c.referred_by_id
    ]
    if blockers and session.scalar(select(or_(*blockers))):
        raise ServiceError(409, "У аккаунта остались связанные записи. Удаление недоступно.")
    session.add(AuditEntry(actor=access.telegram_id, action="user.delete", target=user_id))
    session.execute(delete(Progress).where(Progress.user_id == user.id))
    session.execute(delete(UsageDay).where(UsageDay.user_id == user.id))
    session.execute(delete(XpEvent).where(XpEvent.user_id == user.id))
    session.execute(delete(Achievement).where(Achievement.user_id == user.id))
    session.execute(update(User).where(User.referred_by_id == user.id).values(referred_by_id=None))
    session.delete(user)
