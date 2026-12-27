"""User-facing operations shared by the API and the bot."""

import asyncio
import random
import re
import zlib
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.locking import locked_row

from app.clock import naive_utc
from app.config import get_settings
from app import course_pace
from app.leveling import resolve_band, boss_steps, effective_band, hint_for, is_city_boss, steps_for, story_lines
from app.first_encounters import REPLIES, with_context
from app.content import (
    LANGUAGES,
    MASCOTS,
    chapter_by_id,
    chapters_for,
    get_node,
    is_playable,
    language_meta,
    node_status,
    ordered_nodes,
    place_for,
    scene_script,
    scenes_for,
)
from app.gamification import ACHIEVEMENTS, apply_streak, level_progress
from app.llm import chat_reply, demo_reply, local_conversation_only
from app.models import (
    Achievement, DailyPractice, Payment, Progress, ReferralReward, TrialGrant, TripStop, UsageDay, User, XpEvent,
)
from app.ids import DEMO_ID_BASE, new_email_telegram_id, new_public_id
from app.payments import create_local_payment, create_rollypay_payment, reconcile_payment
from app.premium_text import premium_snapshot
from app.practice import shuffle_steps
from app.lesson_adaptation import adapt
from app.security import hash_password, verify_password
from app.referrals import find_referrer, grant_join_referral, new_referral_code, parse_ref
from app.reminders import local_today

_DEVICE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LEVELS = {"start", "words", "base", "talk", "confident"}
_STUDY_GOALS = {"people", "fun", "growth", "travel", "family", "career", "other"}
MIN_DAILY_GOAL = 5
MAX_DAILY_GOAL = 45


class ServiceError(Exception):
    def __init__(self, status: int, detail):
        self.status = status
        self.detail = detail
        super().__init__(str(detail))


def _code(session: Session) -> str:
    for _ in range(6):
        value = new_referral_code()
        if session.scalar(select(User.id).where(User.referral_code == value)) is None:
            return value
    return new_referral_code() + new_referral_code()[:2]


def grant_weekly_freeze(user: User, now: datetime | None = None) -> bool:
    """Premium keeps one streak freeze each week. A renewal does not stack extras."""
    current = naive_utc(now)
    if not is_premium(user, current):
        return False
    week = f"{current.isocalendar().year}-W{current.isocalendar().week:02d}"
    if user.freeze_week == week:
        return False
    user.freeze_week = week
    if (user.boost_freeze or 0) < 1:
        user.boost_freeze = 1
    return True


def is_premium(user: User, now: datetime | None = None) -> bool:
    current = naive_utc(now)
    return bool(user.premium_until and user.premium_until > current)


def _is_telegram_id(telegram_id: int | None) -> bool:
    return 0 < int(telegram_id or 0) < DEMO_ID_BASE


def is_real_telegram(user: User) -> bool:
    return _is_telegram_id(user.telegram_id)


def is_demo_guest(user: User) -> bool:
    """Device demo accounts. Email buyers are not guests: their own payments still count."""
    return int(user.telegram_id or 0) >= DEMO_ID_BASE


def _usage(session: Session, user: User, today, *, read_only=False) -> UsageDay:
    row = session.scalar(select(UsageDay).where(UsageDay.user_id == user.id, UsageDay.day == today))
    if row is None:
        row = UsageDay(user_id=user.id, day=today, lessons=0, chats=0, hints=0)
        if not read_only:
            session.add(row)
            session.flush()
    return row


def _today(user: User, now: datetime | None = None):
    return local_today(user.timezone, now or datetime.now(timezone.utc))


def completed_study_days(session: Session, user: User, start, end):
    """Local day per completed lesson or story, including days with no quota usage."""
    completed = session.scalars(select(Progress.completed_at).where(
        Progress.user_id == user.id,
        Progress.completed_at >= _day_start_utc(user, start),
        Progress.completed_at < _day_start_utc(user, end + timedelta(days=1)),
    ))
    return [_today(user, moment) for moment in completed]


def _day_start_utc(user: User, today) -> datetime:
    try:
        tz = ZoneInfo(user.timezone or "Europe/Moscow")
    except Exception:
        tz = ZoneInfo("Europe/Moscow")
    midnight = datetime.combine(today, time.min, tzinfo=tz)
    return midnight.astimezone(timezone.utc).replace(tzinfo=None)


def _add_xp(session: Session, user: User, amount: int, reason: str, now: datetime) -> None:
    if amount <= 0:
        return
    user.xp += amount
    session.add(XpEvent(user_id=user.id, amount=amount, reason=reason, created_at=now))


def _unlock(session: Session, user: User, code: str, now: datetime) -> dict | None:
    if code not in ACHIEVEMENTS:
        return None
    exists = session.scalar(
        select(Achievement.id).where(Achievement.user_id == user.id, Achievement.code == code)
    )
    if exists:
        return None
    session.add(Achievement(user_id=user.id, code=code, created_at=now))
    title, text = ACHIEVEMENTS[code]
    return {"code": code, "title": title, "text": text}


def _sync_achievements(session: Session, user: User, now: datetime, extra: list[str] | None = None) -> list[dict]:
    codes = list(extra or [])
    if user.xp >= 100:
        codes.append("xp_100")
    if user.xp >= 500:
        codes.append("xp_500")
    if user.streak >= 3:
        codes.append("streak_3")
    if user.streak >= 7:
        codes.append("streak_7")
    if is_premium(user, now):
        codes.append("premium")
    found = []
    for code in codes:
        item = _unlock(session, user, code, now)
        if item:
            found.append(item)
    return found


def _done(session: Session, user_id: int) -> set[str]:
    return set(session.scalars(select(Progress.node_id).where(Progress.user_id == user_id)))


def limits_for(user: User, now: datetime | None = None) -> dict:
    settings = get_settings()
    premium = is_premium(user, now)
    return {
        "premium": premium,
        "lessons": None if premium else settings.free_lessons_per_day,
        "chat": None if premium else settings.free_chat_messages_per_day,
    }


def usage_view(session: Session, user: User, now: datetime | None = None) -> dict:
    today = _today(user, now)
    # Independent counts avoid multiplying stops by practices. The summary
    # always supplies a row, even before a learner has used any daily quota.
    summary = select(
        select(func.count()).select_from(DailyPractice).filter_by(
            user_id=user.id, day=today, passed=True).scalar_subquery().label("practices"),
        select(func.count()).select_from(TripStop).filter_by(
            user_id=user.id, day=today).scalar_subquery().label("stops"),
    ).subquery()
    rows = session.execute(
        select(UsageDay, summary.c.practices, summary.c.stops, Progress.node_id)
        .select_from(summary)
        .outerjoin(UsageDay, and_(UsageDay.user_id == user.id, UsageDay.day == today))
        .outerjoin(Progress, and_(
            Progress.user_id == user.id,
            Progress.completed_at >= _day_start_utc(user, today),
            Progress.completed_at < _day_start_utc(user, today + timedelta(days=1)),
        ))
    ).all()
    row, practices, stops, _ = rows[0]
    if row is None:
        row = UsageDay(user_id=user.id, day=today, lessons=0, chats=0, hints=0)
    # One Progress per node. Boss and finale IDs can also identify stories.
    study = dict(stories=0, lessons=0, practices=practices, stops=stops)
    for _, _, _, node_id in rows:
        node = get_node(node_id) if node_id else None
        if node and node["kind"] == "story":
            study["stories"] += 1
        elif node and node["kind"] == "lesson":
            study["lessons"] += 1
    caps = limits_for(user, now)
    return {
        "day": today.isoformat(),
        "lessons": row.lessons,
        "lessons_limit": caps["lessons"],
        "chat": row.chats,
        "chat_limit": caps["chat"],
        "studied_minutes": row.lessons * 5,
        "study_today": study,
        "hints": row.hints or 0,
        "hints_limit": 10 if caps["premium"] else 5,
        "call_seconds": int(row.call_seconds or 0),
        "call_limit": None if caps["premium"] else 180,
    }


def spend_hint(session: Session, user: User, lesson_id: str, step_index: int, stage: int, now: datetime | None = None) -> dict:
    user = locked_row(session, User, User.id == user.id)
    node = _available_lesson(user, lesson_id, _done(session, user.id), now)
    track = course_pace.route(session, user)
    steps = steps_for(node["id"], track)
    if is_city_boss(node):
        steps = steps + boss_steps(node, track)
    steps, _ = adapt(session, user, lesson_id, steps)
    if not 0 <= int(step_index) < len(steps):
        raise ServiceError(400, "Нет такого шага")
    today = _today(user, now)
    row = _usage(session, user, today)
    limit = 10 if is_premium(user, now) else 5
    used = row.hints or 0
    if used >= limit:
        raise ServiceError(429, {
            "code": "hints",
            "message": "Подсказки на сегодня закончились. В Premium их десять в день.",
            "hints": used,
            "hints_limit": limit,
            "remaining": 0,
        })
    row.hints = used + 1
    session.commit()
    hint = hint_for(steps[int(step_index)], stage)
    return {**hint, "hints": row.hints, "hints_limit": limit, "remaining": limit - row.hints}


def serialize_user(session: Session, user: User, now: datetime | None = None) -> dict:
    from app.studio import passport
    from app.wardrobe import read_slots
    now_n = naive_utc(now)
    level, into, need = level_progress(user.xp)
    unlocked = {
        row.code: row.created_at.isoformat() if row.created_at else ""
        for row in session.scalars(select(Achievement).where(Achievement.user_id == user.id))
    }
    achievements = []
    for code, (title, text) in ACHIEVEMENTS.items():
        achievements.append({
            "code": code,
            "title": title,
            "text": text,
            "unlocked": code in unlocked,
            "unlocked_at": unlocked.get(code, ""),
        })
    from app.promo import unlocked_mascots
    mascot = MASCOTS.get(user.mascot, {})
    language = LANGUAGES.get(user.language, {})
    return {
        "id": user.id,
        "name": user.first_name or "Ученик",
        "username": user.username or "",
        "language": user.language,
        "language_name": language.get("name", ""),
        **({"passport": passport(session, user)} if user.language == "en" else {}),
        "city": language.get("city", ""),
        "mascot": user.mascot,
        "mascot_name": mascot.get("name", ""),
        "mascots_unlocked": unlocked_mascots(session, user),
        "xp": user.xp,
        "level": level,
        "level_xp": into,
        "level_goal": need,
        "streak": user.streak,
        "premium": is_premium(user, now_n),
        "premium_until": user.premium_until.isoformat() if user.premium_until else None,
        **(
            premium_snapshot(user.premium_until, now_n, user.timezone)
            if is_premium(user, now_n)
            else {"days_left": None, "hours_left": None, "premium_left": "", "premium_until_label": ""}
        ),
        "is_guest": is_demo_guest(user),
        "timezone": user.timezone or "Europe/Moscow",
        "reminder_time": user.reminder_time or "",
        "reminders": bool(user.reminders_on) if user.reminders_on is not None else True,
        "daily_goal": user.daily_goal or 15,
        "onboarded": bool(user.onboarded and user.language and user.mascot),
        "referral_code": user.referral_code,
        "public_id": user.public_id or "",
        "email": user.email or "",
        "has_telegram": bool(user.telegram_id and user.telegram_id > 0),
        "english_level": user.english_level or "",
        "study_goal": user.study_goal or "",
        "languages": [code for code in (user.languages or "").split(",") if code],
        "placement_level": user.placement_level or "",
        "trial_used": bool(user.trial_used),
        "coins": user.coins or 0,
        "outfit": user.equipped or "",
        "outfits": [item for item in read_slots(user).values() if item],
        "boosts": {"freeze": user.boost_freeze or 0, "double": user.boost_double or 0},
        "pet": pet_view(user.xp),
        "kids_mode": bool(user.kids_mode),
        "private_profile": bool(user.private_profile),
        "consent_voice": bool(user.consent_voice_at),
        "look": {"name": user.look_name or "", "tint": user.look_tint or ""},
        "access": _access_view(session, user),
        "usage": usage_view(session, user, now_n),
        "achievements": achievements,
        "home": _home(session, user, now_n),
    }


def _home(session: Session, user: User, now: datetime) -> dict:
    from app.engagement import home_extra

    try:
        return home_extra(session, user, now)
    except Exception:
        return {}


def pet_view(xp: int) -> dict:
    if xp >= 500:
        return {"code": "elder", "title": "Взрослый"}
    if xp >= 200:
        return {"code": "grown", "title": "Подросток"}
    if xp >= 50:
        return {"code": "cub", "title": "Малыш"}
    return {"code": "sprout", "title": "Кроха"}


def _access_view(session: Session, user: User) -> dict | None:
    from app.admin_service import resolve_admin

    access = resolve_admin(session, user.telegram_id or 0)
    if access is None:
        return None
    return {"role": access.role, "can_invite": access.can_invite}


def get_or_create_user(
    session: Session,
    telegram_id: int,
    username: str | None = None,
    first_name: str = "",
    start_param: str = "",
    ip: str = "",
) -> tuple[User, bool]:
    # Telegram entry points pass "" if the handle was removed. An ID-only
    # lookup has no fresh profile information and leaves the handle unchanged.
    if not _is_telegram_id(telegram_id):
        username = ""
    user = session.scalar(select(User).where(User.telegram_id == telegram_id))
    granted = False
    created = False
    if user is None:
        candidate = User(
            telegram_id=telegram_id,
            username=(username or "")[:64],
            first_name=(first_name or "")[:128],
            referral_code=_code(session),
            public_id=mint_public_id(session),
            timezone="Europe/Moscow",
            daily_goal=15,
        )
        session.add(candidate)
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            user = session.scalar(select(User).where(User.telegram_id == telegram_id))
            if user is None:
                raise
        else:
            user = candidate
            created = True
    if created and user is not None:
        from app.analytics import CAMPAIGNS

        if is_real_telegram(user) and start_param in CAMPAIGNS:
            user.acquisition_source = start_param
        referrer = find_referrer(session, parse_ref(start_param))
        if referrer and referrer.id != user.id:
            user.referred_by_id = referrer.id
            granted = grant_join_referral(session, referrer, user)
            if granted:
                _unlock(session, referrer, "referral", naive_utc())
            else:
                user.referred_by_id = None
    elif user is not None:
        if username is not None:
            user.username = username[:64]
        if first_name:
            user.first_name = first_name[:128]
    if user is not None and not user.public_id:
        user.public_id = mint_public_id(session)
    if user is None:
        raise ServiceError(500, "Не удалось создать профиль")
    from app.partners import note_partner_start

    note_partner_start(session, user, created, start_param, ip)
    return user, granted


def mint_public_id(session: Session) -> str:
    for _ in range(8):
        code = new_public_id()
        if session.scalar(select(User.id).where(User.public_id == code)) is None:
            return code
    raise ServiceError(500, "Не удалось выдать номер")


def _clean_email(email: str) -> str:
    value = (email or "").strip().lower()
    if not _EMAIL.match(value) or len(value) > 255:
        raise ServiceError(400, "Проверь почту")
    return value


def _clean_password(password: str) -> str:
    if not password or len(password) < 8 or len(password) > 128:
        raise ServiceError(400, "Пароль от 8 символов")
    if len(password.encode("utf-8")) > 72:
        raise ServiceError(400, "Пароль слишком длинный. Максимум 72 байта в UTF-8.")
    return password


def register_account(session: Session, email: str, password: str, name: str = "") -> User:
    email_n = _clean_email(email)
    password_n = _clean_password(password)
    taken = session.scalar(select(User.id).where(func.lower(User.email) == email_n))
    if taken:
        raise ServiceError(409, "Эта почта уже занята")
    label = (name or email_n.split("@")[0])[:128]
    user = None
    for _ in range(5):
        candidate = User(
            telegram_id=new_email_telegram_id(),
            username="",
            first_name=label,
            email=email_n,
            password_hash=hash_password(password_n),
            referral_code=_code(session),
            public_id=mint_public_id(session),
            timezone="Europe/Moscow",
            daily_goal=15,
        )
        session.add(candidate)
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            continue
        user = candidate
        break
    if user is None:
        raise ServiceError(500, "Не удалось создать аккаунт")
    return user


def login_account(session: Session, email: str, password: str) -> User:
    email_n = (email or "").strip().lower()
    user = session.scalar(select(User).where(func.lower(User.email) == email_n))
    if user is None or not verify_password(password or "", user.password_hash or ""):
        raise ServiceError(401, "Почта или пароль не подошли")
    return user


def link_account(session: Session, user: User, email: str, password: str) -> User:
    if user.email:
        raise ServiceError(409, "Почта уже привязана")
    email_n = _clean_email(email)
    password_n = _clean_password(password)
    taken = session.scalar(select(User.id).where(func.lower(User.email) == email_n))
    if taken:
        raise ServiceError(409, "Эта почта уже занята")
    user.email = email_n
    user.password_hash = hash_password(password_n)
    session.flush()
    return user


def start_trial(session: Session, user: User) -> User:
    if not is_real_telegram(user):
        raise ServiceError(403, "Три дня Premium открываются через Telegram. По почте Premium подключается в профиле.")
    telegram_id = int(user.telegram_id)
    if user.trial_used or session.get(TrialGrant, telegram_id) is not None:
        raise ServiceError(409, "Пробные 3 дня уже были")
    now = naive_utc()
    base = user.premium_until if user.premium_until and user.premium_until > now else now
    user.premium_until = base + timedelta(days=3)
    user.trial_used = True
    session.add(TrialGrant(telegram_id=telegram_id))
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise ServiceError(409, "Пробные 3 дня уже были") from None
    return user


def demo_telegram_id(device_id: str) -> int:
    if not _DEVICE.match(device_id or ""):
        raise ServiceError(400, "Некорректный идентификатор устройства")
    return DEMO_ID_BASE + (zlib.crc32(device_id.encode()) % 1_000_000_000)


def _check_zone(name: str) -> str:
    try:
        ZoneInfo(name)
    except Exception as exc:
        raise ServiceError(400, "Неизвестный часовой пояс") from exc
    return name


def _apply_profile(user: User, data: dict, *, require: bool, session: Session | None = None) -> None:
    language = data.get("language", None)
    mascot = data.get("mascot", None)
    goal = data.get("daily_goal", None)
    reminder = data.get("reminder_time", None)
    zone = data.get("timezone", None)
    if require and not all([language, mascot, goal, zone]):
        raise ServiceError(400, "Нужны язык, спутник, цель и часовой пояс")
    if language is not None:
        if language not in LANGUAGES:
            raise ServiceError(400, "Такого языка нет")
        user.language = language
    if mascot is not None:
        if mascot not in MASCOTS:
            raise ServiceError(400, "Такого спутника нет")
        if MASCOTS[mascot].get("secret") and mascot != user.mascot:
            from app.promo import mascot_unlocked
            if session is None or not mascot_unlocked(session, user, mascot):
                raise ServiceError(403, "Этот спутник пока закрыт")
        user.mascot = mascot
    if goal is not None:
        if type(goal) is not int or not MIN_DAILY_GOAL <= goal <= MAX_DAILY_GOAL:
            raise ServiceError(400, f"Цель — от {MIN_DAILY_GOAL} до {MAX_DAILY_GOAL} минут в день")
        user.daily_goal = goal
    level = data.get("english_level", None)
    if level:
        if level not in _LEVELS:
            raise ServiceError(400, "Неизвестный уровень")
        user.english_level = level
    study = data.get("study_goal", None)
    if study:
        if study not in _STUDY_GOALS:
            raise ServiceError(400, "Неизвестная цель")
        user.study_goal = study
    languages = data.get("languages", None)
    if isinstance(languages, list):
        clean = []
        for code in languages:
            if code in LANGUAGES and code not in clean:
                clean.append(code)
        if len(clean) > 3:
            raise ServiceError(400, "Можно выбрать до трёх языков")
        user.languages = ",".join(clean)
    placement = data.get("placement_level", None)
    if placement:
        if placement not in _LEVELS:
            raise ServiceError(400, "Неизвестный уровень")
        user.placement_level = placement
    if "kids_mode" in data and data.get("kids_mode") is not None:
        user.kids_mode = bool(data["kids_mode"])
    if data.get("private_profile") is not None:
        user.private_profile = bool(data["private_profile"])
    age = data.get("age_band", None)
    if age:
        if age not in {"under14", "teen", "adult"}:
            raise ServiceError(400, "Неизвестная возрастная группа")
        if user.age_band in {"under14", "teen"} and age != user.age_band:
            raise ServiceError(400, "Для изменения возрастной группы обратись в поддержку")
        user.age_band = age
        if age == "under14":
            user.kids_mode = True
    if user.age_band == "under14":
        user.kids_mode = True
    consent_terms = data.get("consent_terms", None)
    consent_voice = data.get("consent_voice", None)
    if require and (age or consent_terms is not None or consent_voice is not None):
        if age not in {"under14", "teen", "adult"} or not consent_terms:
            raise ServiceError(400, "Нужны возраст и согласие на условия")
    if consent_terms:
        user.consent_terms_at = naive_utc()
    if consent_voice is not None:
        user.consent_voice_at = (user.consent_voice_at or naive_utc()) if consent_voice else None
    if "reminders" in data and data.get("reminders") is not None:
        user.reminders_on = bool(data["reminders"])
    look_name = data.get("look_name", None)
    if look_name is not None:
        user.look_name = str(look_name).strip()[:32]
    look_tint = data.get("look_tint", None)
    if look_tint is not None:
        if look_tint not in {"", "gold", "rose", "sea"}:
            raise ServiceError(400, "Такого оттенка нет")
        user.look_tint = look_tint
    if reminder is not None:
        if reminder and not _CLOCK.match(reminder):
            raise ServiceError(400, "Время в формате ЧЧ:ММ")
        user.reminder_time = reminder
    if zone is not None:
        user.timezone = _check_zone(zone)
    if user.language and user.mascot:
        user.onboarded = True


def public_payload() -> dict:
    settings = get_settings()
    mascots = sorted(MASCOTS.values(), key=lambda item: item["order"])
    return {
        "bot_username": settings.bot_username.lstrip("@"),
        "prices": {"month": settings.premium_month_rub, "year": settings.premium_year_rub},
        "rollypay_enabled": settings.rollypay_enabled,
        "stars": {"month": int(settings.stars_price_month), "year": int(settings.stars_price_year)},
        "limits": {
            "lessons": settings.free_lessons_per_day,
            "chat": settings.free_chat_messages_per_day,
        },
        "demo": bool(settings.demo_mode or settings.public_demo),
        "mascots": [
            {"id": m["id"], "name": m["name"], "trait": m["trait"], "blurb": m["blurb"], "map_line": m["map_line"]}
            for m in mascots
        ],
        "languages": [
            {
                "code": lang["code"],
                "name": lang["name"],
                "native": lang["native"],
                "city": lang["city"],
                "country": lang["country"],
                "tts": lang["tts"],
                "available": True,
            }
            for lang in LANGUAGES.values()
        ],
    }


def path_payload(session: Session, user: User) -> dict:
    if not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    done = _done(session, user.id)
    meta = language_meta(user.language)
    chapters = []
    flat = ordered_nodes(user.language)
    index_of = {item["id"]: i for i, item in enumerate(flat)}
    for chapter in chapters_for(user.language):
        nodes = []
        lesson_total = 0
        lesson_done = 0
        for node in chapter["nodes"]:
            status = node_status(flat, index_of[node["id"]], done)
            if chapter.get("premium") and not is_premium(user) and status != "done":
                status = "locked"
            if node["kind"] == "lesson":
                lesson_total += 1
                if status == "done":
                    lesson_done += 1
            nodes.append({
                "id": node["id"],
                "kind": node["kind"],
                "title": node["title"],
                "skill": node.get("skill", "story"),
                "xp": node.get("xp", 0),
                "status": status,
            })
        unlocked = nodes[0]["status"] != "locked"
        chapters.append({
            "id": chapter["id"],
            "index": chapter["index"],
            "title": chapter["title"],
            "subtitle": chapter["subtitle"],
            "quest_title": chapter["quest_title"],
            "quest_text": chapter["quest_text"],
            "reward_xp": chapter["reward_xp"],
            "premium": bool(chapter.get("premium")),
            **_node_place(chapter),
            "unlocked": unlocked and not (chapter.get("premium") and not is_premium(user)),
            "complete": all(node["status"] == "done" for node in nodes),
            "lessons_done": lesson_done,
            "lessons_total": lesson_total,
            "nodes": nodes,
        })
    mascot = MASCOTS.get(user.mascot, MASCOTS["parrot"])
    track = course_pace.route(session, user)
    return {"language": meta, "mascot_line": mascot["map_line"], "chapters": chapters,
            "pace": track.public() if isinstance(track, course_pace.Track) else None}


def _city_locked(user: User, node: dict, now: datetime | None = None) -> bool:
    chapter = chapter_by_id(node["chapter_id"])
    return bool(chapter and chapter.get("premium") and not is_premium(user, now))


def _node_place(chapter: dict | None) -> dict:
    if not chapter:
        return {}
    key, label = place_for(chapter["id"])
    return {"city": chapter.get("city") or key, "city_name": chapter.get("city_name") or label}


def _available_lesson(user: User, lesson_id: str, done: set[str], now: datetime | None = None) -> dict:
    node = get_node(lesson_id)
    if node is None or node["kind"] != "lesson" or node["language"] != user.language:
        raise ServiceError(404, "Урок не найден")
    if _city_locked(user, node, now):
        raise ServiceError(403, "Этот город открыт с Premium")
    if not is_playable(lesson_id, done):
        raise ServiceError(403, "Этот урок ещё закрыт")
    return node


def lesson_formats(session: Session, user: User, lesson_id: str) -> dict:
    """Preview only the types of activities at the learner's current difficulty.

    No prompts, answers, progress writes, quota reservations or study tokens.
    Unlocking the full lesson still goes through _available_lesson.
    """
    node = get_node(lesson_id)
    if not node or node["language"] != user.language or node["kind"] != "lesson":
        raise ServiceError(404, "Урок не найден")
    if _city_locked(user, node):
        raise ServiceError(403, "Этот город открыт с Premium")
    track = course_pace.route(session, user)
    steps = steps_for(lesson_id, track)
    if is_city_boss(node):
        steps = steps + boss_steps(node, track)
    steps, _ = adapt(session, user, lesson_id, steps)
    return {"formats": [step["type"] for step in steps]}


def lesson_payload(session: Session, user: User, lesson_id: str) -> dict:
    done = _done(session, user.id)
    node = _available_lesson(user, lesson_id, done)
    meta = language_meta(user.language)
    chapter = chapter_by_id(node["chapter_id"])
    track = course_pace.route(session, user)
    band = effective_band(track, chapter["index"] if chapter else 1)
    steps = steps_for(node["id"], track)
    boss = is_city_boss(node)
    if boss:
        steps = steps + boss_steps(node, track)
    steps, adaptation = adapt(session, user, lesson_id, steps)
    steps = [with_context(user.language, step) for step in shuffle_steps(steps)]
    return {
        **({"adaptation": adaptation} if adaptation else {}),
        "id": node["id"],
        "title": node["title"],
        **_node_place(chapter),
        "skill": node["skill"],
        "xp": node["xp"],
        "tts": meta["tts"],
        "language": user.language,
        "band": band,
        "pace": track.public() if isinstance(track, course_pace.Track) else None,
        "boss": boss,
        "replay": lesson_id in done,
        "steps": steps,
    }


# This practice question has no reward of its own. Completion still requires
# the server-issued comprehension check for this exact scene and learner.
_LONDON_OPENING = "Hello! What can I get you?"
_CAFE_REPLIES = {
    **REPLIES,
    _LONDON_OPENING: (
        "Привет! Что вам принести?", "Как попросить кофе с собой?",
        "A coffee to go, please.", "A coffee for here, please.",
        "To go — с собой. For here — чтобы выпить здесь.", "Кофе с собой, пожалуйста.",
    ),
    "Would you like anything else?": (
        "Хотите что-нибудь ещё?", "Как вежливо попросить счёт?",
        "Just the bill, please.", "Another coffee, please.",
        "The bill — счёт. Another coffee — ещё один кофе.", "Только счёт, пожалуйста.",
    ),
    "Could I get you anything else, or shall I bring the bill?": (
        "Вам что-нибудь ещё или принести счёт?", "Как вежливо попросить счёт?",
        "Just the bill, please.", "Another coffee, please.",
        "The bill — счёт. Another coffee — ещё один кофе.", "Только счёт, пожалуйста.",
    ),
    "I'm easy either way, but that last pot really hit the spot.": (
        "Мне оба варианта подходят, но тот чай был как раз кстати.",
        "Как поддержать похвалу чаю?", "Exactly what I needed!", "It wasn’t my cup of tea.",
        "Hit the spot — попасть в точку. Not my cup of tea — не в моём вкусе.", "Именно то, что мне было нужно!",
    ),
}


def _cafe_practice(lines: list[dict]) -> dict | None:
    phrase = next((line["text"] for line in lines if line["speaker"] == "npc"), "")
    if phrase not in _CAFE_REPLIES:
        return None
    translation, prompt, answer, alternative, hint, meaning = _CAFE_REPLIES[phrase]
    options = [{"id": "a", "text": answer}, {"id": "b", "text": alternative}]
    random.shuffle(options)
    practice = dict(phrase=phrase, translation=translation, prompt=prompt, options=options,
                    answer="a", hint=hint, meaning=meaning)
    if phrase == _LONDON_OPENING:
        # A choice follows its ID even when the two orders switch places.
        practice["serving"] = {"outcomes": {
            "a": {"vessel": "takeaway", "reply": "Here's your coffee to go.",
                  "explanation": "Вот ваш кофе с собой."},
            "b": {"vessel": "cup", "reply": "I'll bring it to your table.",
                  "explanation": "Принесу кофе к вашему столику."},
        }}
    return practice


def story_payload(session: Session, user: User, story_id: str) -> dict:
    node = get_node(story_id)
    if node is None or node["kind"] != "story" or node["language"] != user.language:
        raise ServiceError(404, "Сцена не найдена")
    if not is_playable(story_id, _done(session, user.id)):
        raise ServiceError(403, "Эта сцена ещё закрыта")
    if _city_locked(user, node):
        raise ServiceError(403, "Этот город открыт с Premium")
    chapter = chapter_by_id(node["chapter_id"])
    track = course_pace.route(session, user)
    lines = story_lines(node["id"], track) or node["lines"]
    return {
        "id": node["id"],
        "title": node["title"],
        **_node_place(chapter),
        "lines": lines,
        "practice": _cafe_practice(lines) if story_id == f"{user.language}-1-story" else None,
        "xp": node["xp"],
        "band": effective_band(track, chapter["index"] if chapter else 1),
        "pace": track.public() if isinstance(track, course_pace.Track) and node["id"] in {"en-1-story", "en-2-story", "en-3-story", "en-4-story"} else None,
    }


def _next_node(user: User, node_id: str, done: set[str], now: datetime | None = None) -> dict | None:
    nodes = ordered_nodes(user.language)
    for index, node in enumerate(nodes):
        if node["id"] != node_id or index + 1 >= len(nodes):
            continue
        target = index + 1
        if node["chapter_id"].endswith("-workshop"):
            if nodes[target]["chapter_id"] != node["chapter_id"]:
                return None
        else:
            while target < len(nodes) and nodes[target]["chapter_id"].endswith("-workshop"):
                target += 1
        if target >= len(nodes):
            return None
        nxt = nodes[target]
        if node_status(nodes, target, done) == "current" and not _city_locked(user, nxt, now):
            return {"id": nxt["id"], "kind": nxt["kind"], "title": nxt["title"]}
    return None


def _finish_chapter_rewards(session: Session, user: User, node: dict, done: set[str], now: datetime) -> tuple[int, str | None, list[dict]]:
    chapter = chapter_by_id(node["chapter_id"])
    if chapter is None:
        return 0, None, []
    ids = [item["id"] for item in chapter["nodes"]]
    if not all(item in done for item in ids):
        return 0, None, []
    reason = f"chapter:{chapter['id']}"
    already = session.scalar(select(XpEvent.id).where(XpEvent.user_id == user.id, XpEvent.reason == reason))
    gained = 0
    unlocked = []
    if already is None:
        gained = chapter["reward_xp"]
        _add_xp(session, user, gained, reason, now)
        from app.wardrobe import grant_chapter_gift

        grant_chapter_gift(session, user, chapter["index"])
    if chapter["index"] == 1:
        item = _unlock(session, user, "chapter_1", now)
        if item:
            unlocked.append(item)
    # Chapter numbers are stable IDs, not the current order on the route.
    following = _next_node(user, node["id"], done, now)
    opened = get_node(following["id"])["chapter_id"] if following else None
    return gained, opened, unlocked


def _claim_daily(session: Session, user: User, today, now: datetime, *, speaking_lesson: bool = False) -> list[dict]:
    """Grant one-time daily quest XP when the condition is already true."""
    row = _usage(session, user, today, read_only=True)
    start = _day_start_utc(user, today)
    xp_today = session.scalar(
        select(func.coalesce(func.sum(XpEvent.amount), 0)).where(
            XpEvent.user_id == user.id, XpEvent.created_at >= start
        )
    ) or 0
    checks = {
        "lesson": (row.lessons >= 1, 10),
        "xp": (xp_today >= 20, 10),
        "talk": (row.chats >= 1 or speaking_lesson, 10),
    }
    notes = []
    for code, (ok, amount) in checks.items():
        if not ok:
            continue
        reason = f"quest:{code}:{today.isoformat()}"
        exists = session.scalar(select(XpEvent.id).where(XpEvent.user_id == user.id, XpEvent.reason == reason))
        if exists:
            continue
        _add_xp(session, user, amount, reason, now)
        notes.append({"id": code, "xp": amount})
    return notes


def _iso_week(day) -> str:
    iso = day.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _mark_studied(user: User, now: datetime, today) -> None:
    """One free freeze a week covers exactly one missed day. A bought freeze is the spare."""
    gap = (today - user.last_study_date).days if user.last_study_date is not None else 0
    missed_one = gap == 2
    week = _iso_week(today)
    if missed_one and (user.streak_freeze_week or "") != week:
        user.streak_freeze_week = week
        user.streak = (user.streak or 0) + 1
    elif missed_one and (user.boost_freeze or 0) > 0:
        user.boost_freeze -= 1
        user.streak = (user.streak or 0) + 1
    else:
        user.streak = apply_streak(user.streak, user.last_study_date, today)
    user.last_study_date = today
    user.last_study_at = now


def complete_lesson(session: Session, user: User, lesson_id: str, mistakes: int, combo: int = 0, now: datetime | None = None, *, studied_band: str | None = None) -> dict:
    user = locked_row(session, User, User.id == user.id)
    if not user.onboarded:
        raise ServiceError(400, "Сначала пройди знакомство")
    done = _done(session, user.id)
    node = _available_lesson(user, lesson_id, done, now)
    now_n = naive_utc(now)
    today = _today(user, now or datetime.now(timezone.utc))
    if lesson_id in done:
        session.commit()  # close the new check even on a replay
        return {
            "xp_gained": 0, "chapter_xp": 0, "perfect": False, "replay": True,
            "user": serialize_user(session, user, now_n), "unlocked_achievements": [],
            "quests": [], "chapter_unlocked": None, "next": _next_node(user, lesson_id, done, now_n),
        }
    row = _usage(session, user, today)
    cap = limits_for(user, now_n)["lessons"]
    if cap is not None and row.lessons >= cap:
        raise ServiceError(429, {
            "code": "limit",
            "kind": "lesson",
            "message": f"На сегодня бесплатные испытания закончились ({cap} из {cap}). Premium снимает лимит.",
        })
    mistakes = max(0, min(int(mistakes), 30))
    perfect = mistakes == 0
    gained = node["xp"] + (5 if perfect else 0)
    streak = max(0, min(int(combo or 0), 20))
    if streak >= 8:
        gained = int(gained * 2)
    elif streak >= 4:
        gained = int(gained * 1.5)
    user.coins = (user.coins or 0) + 8
    from app.engagement import grant_cracker

    grant_cracker(user, today)
    if user.boost_double:
        gained *= 2
        user.boost_double -= 1
    session.add(Progress(
        user_id=user.id, node_id=lesson_id, mistakes=mistakes, xp=gained, completed_at=now_n,
    ))
    row.lessons += 1
    _add_xp(session, user, gained, f"lesson:{lesson_id}", now_n)
    done.add(lesson_id)
    chapter_xp, opened, chapter_badges = _finish_chapter_rewards(session, user, node, done, now_n)
    _mark_studied(user, now_n, today)
    badges = _sync_achievements(session, user, now_n, ["first_lesson"])
    if perfect:
        item = _unlock(session, user, "perfect", now_n)
        if item:
            badges.append(item)
    badges.extend(chapter_badges)
    studied = course_pace.Track(studied_band) if studied_band else course_pace.route(session, user)
    speaking_lesson = any(step["type"] == "speak" for step in steps_for(lesson_id, studied))
    quests = _claim_daily(session, user, today, now_n, speaking_lesson=speaking_lesson)
    badges.extend(_sync_achievements(session, user, now_n))
    session.commit()
    fresh = _done(session, user.id)
    return {
        "xp_gained": gained + chapter_xp,
        "chapter_xp": chapter_xp,
        "perfect": perfect,
        "replay": False,
        "user": serialize_user(session, user, now_n),
        "unlocked_achievements": badges,
        "quests": quests,
        "chapter_unlocked": opened,
        "next": _next_node(user, lesson_id, fresh, now_n),
    }


def complete_story(session: Session, user: User, story_id: str, now: datetime | None = None) -> dict:
    user = locked_row(session, User, User.id == user.id)
    if not user.onboarded:
        raise ServiceError(400, "Сначала пройди знакомство")
    node = get_node(story_id)
    if node is None or node["kind"] != "story" or node["language"] != user.language:
        raise ServiceError(404, "Сцена не найдена")
    if _city_locked(user, node):
        raise ServiceError(403, "Этот город открыт с Premium")
    done = _done(session, user.id)
    if not is_playable(story_id, done):
        raise ServiceError(403, "Эта сцена ещё закрыта")
    now_n = naive_utc(now)
    today = _today(user, now or datetime.now(timezone.utc))
    existing = session.scalar(select(Progress).where(Progress.user_id == user.id, Progress.node_id == story_id))
    gained = 0 if existing else node["xp"]
    if existing is None:
        session.add(Progress(user_id=user.id, node_id=story_id, mistakes=0, xp=gained, completed_at=now_n))
        _add_xp(session, user, gained, f"story:{story_id}", now_n)
    done.add(story_id)
    if not existing:
        _mark_studied(user, now_n, today)
    badges = _sync_achievements(session, user, now_n)
    session.commit()
    return {
        "xp_gained": gained,
        "user": serialize_user(session, user, now_n),
        "unlocked_achievements": badges,
        "next": _next_node(user, story_id, _done(session, user.id)),
    }


def study_plan(session: Session, user: User, today, done, can_start: bool) -> list:
    """A short queue with evidence for each suggestion, recalculated after practice."""
    from app.models import StudyCheck, WordCard, Mistake

    items = []
    due = session.scalar(select(func.count(WordCard.id)).where(
        WordCard.user_id == user.id, WordCard.due <= today))
    if due:
        items.append(dict(title="Повтори слова", reason=f"Карточек на сегодня · {due}", url="/words"))
    missed = session.scalar(select(Mistake).where(
        Mistake.user_id == user.id, Mistake.misses > 0).order_by(
        Mistake.misses.desc(), Mistake.last_at.desc()).limit(1))
    if missed:
        items.append(dict(title="Разбери ошибки", reason=f"Трудная фраза · {missed.phrase}", url="/mistakes"))
    # Replaying without mistakes retires the suggestion, without altering first-pass XP.
    weak = session.scalars(select(Progress.node_id).outerjoin(StudyCheck,
        (StudyCheck.user_id == Progress.user_id) & (StudyCheck.node_id == Progress.node_id)
    ).where(Progress.user_id == user.id, Progress.node_id.startswith(user.language + "-"),
            Progress.mistakes > 0, (StudyCheck.completed_at.is_(None)) | (StudyCheck.mistakes > 0)
    ).order_by(Progress.mistakes.desc(), Progress.completed_at.desc()).limit(10))
    for key in weak:
        node = get_node(key)
        if node and node["kind"] == "lesson" and not _city_locked(user, node):
            items.append(dict(title=node["title"], reason="В проверке были ошибки. Повтори без расхода лимита.",
                              url="/trial/" + key))
            break
    nodes = ordered_nodes(user.language)
    for i, node in enumerate(nodes):
        if node_status(nodes, i, done) != "current" or _city_locked(user, node):
            continue
        if not can_start and node["kind"] == "lesson":
            continue
        path = "/story/" if node["kind"] == "story" else "/trial/"
        items.append(dict(title=node["title"], reason="Следующий шаг на карте", url=path + node["id"]))
        break
    return items[:max(1, min(4, (user.daily_goal or 10) // 5))]


def quests_payload(session: Session, user: User, now: datetime | None = None) -> dict:
    if not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    now_n = naive_utc(now)
    today = _today(user, now or datetime.now(timezone.utc))
    row = _usage(session, user, today, read_only=True)
    start = _day_start_utc(user, today)
    xp_today = session.scalar(
        select(func.coalesce(func.sum(XpEvent.amount), 0)).where(
            XpEvent.user_id == user.id, XpEvent.created_at >= start
        )
    ) or 0
    daily = [
        {"id": "lesson", "title": "Одно испытание", "text": "Заверши любое испытание сегодня", "reward": 10,
         "progress": min(row.lessons, 1), "target": 1, "done": row.lessons >= 1},
        {"id": "xp", "title": "20 XP", "text": "Набери 20 XP за сегодня", "reward": 10,
         "progress": min(int(xp_today), 20), "target": 20, "done": xp_today >= 20},
        {"id": "talk", "title": "Живое слово", "text": "Напиши собеседнику или пройди испытание с речью", "reward": 10,
         "progress": 1 if row.chats else 0, "target": 1, "done": row.chats >= 1},
    ]
    # An earned daily reward stays completed across changes of course or difficulty.
    if not daily[2]["done"] and session.scalar(select(XpEvent.id).where(
            XpEvent.user_id == user.id, XpEvent.reason == f"quest:talk:{today.isoformat()}")) is not None:
        daily[2].update(done=True, progress=1)
    done = _done(session, user.id)
    story = []
    for chapter in chapters_for(user.language):
        ids = [node["id"] for node in chapter["nodes"]]
        finished = sum(1 for item in ids if item in done)
        quest_open = is_playable(ids[0], done) and not _city_locked(user, chapter["nodes"][0])
        story.append({
            "id": chapter["id"],
            "title": chapter["quest_title"],
            "text": chapter["quest_text"],
            "chapter": chapter["title"],
            "reward": chapter["reward_xp"],
            "progress": finished,
            "target": len(ids),
            "done": finished == len(ids),
            "unlocked": quest_open,
        })
    cap = limits_for(user, now_n)["lessons"]
    plan = study_plan(session, user, today, done, cap is None or row.lessons < cap)
    return {"daily": daily, "story": story, "plan": plan, "usage": usage_view(session, user, now_n)}


def _tutor_skill(session: Session, user: User) -> str:
    """Only a course skill name leaves the database, never learner answers."""
    from app.models import StudyCheck

    recent = session.execute(select(Progress.node_id, Progress.mistakes, StudyCheck.mistakes,
                                    StudyCheck.completed_at).outerjoin(StudyCheck,
        (StudyCheck.user_id == Progress.user_id) & (StudyCheck.node_id == Progress.node_id)
    ).where(Progress.user_id == user.id, Progress.node_id.startswith(user.language + "-"))
        .order_by(Progress.completed_at.desc(), Progress.id.desc()).limit(6))
    for node_id, first, latest, finished in recent:
        if (latest if finished else first):
            skill = (get_node(node_id) or {}).get("skill")
            if skill:
                return skill
    return ""


async def send_chat(
    session: Session,
    user: User,
    *,
    scene: str,
    text: str,
    history: list[dict],
    hint_only: bool,
    focus: str = "dialogue",
    now: datetime | None = None,
) -> dict:
    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    if not scene_script(user.language, scene):
        raise ServiceError(404, "Нет такой сцены")
    clean_history = []
    for item in (history or [])[-8:]:
        if not isinstance(item, dict):
            continue
        role = "assistant" if item.get("role") == "assistant" else "user"
        body = str(item.get("text") or "")[:400]
        if body.strip():
            clean_history.append({"role": role, "text": body})
    now_n = naive_utc(now)
    today = _today(user, now or datetime.now(timezone.utc))
    mascot_name = MASCOTS.get(user.mascot, MASCOTS["parrot"])["name"]
    if hint_only or not text.strip():
        result = demo_reply(user.language, scene, clean_history, "", focus)
        result["usage"] = usage_view(session, user, now_n)
        return result
    if len(text) > 400:
        raise ServiceError(400, "Слишком длинное сообщение")
    user = locked_row(session, User, User.id == user.id)
    row = _usage(session, user, today)
    cap = limits_for(user, now_n)["chat"]
    if cap is not None and row.chats >= cap:
        session.rollback()  # release the quota lock before FastAPI schedules cleanup
        raise ServiceError(429, {
            "code": "limit",
            "kind": "chat",
            "message": f"Бесплатные сообщения на сегодня закончились ({cap} из {cap}). Premium снимает лимит.",
        })
    row.chats += 1
    # Reserve quota before awaiting a provider. No DB lock across a network request.
    weak_skill = "" if scene == "free" else _tutor_skill(session, user)
    course_band = resolve_band(course_pace.route(session, user))
    session.commit()
    result = await chat_reply(
        get_settings(),
        language=user.language,
        scene_id=scene,
        history=clean_history,
        user_text=text.strip(),
        mascot_name=mascot_name,
        mascot_id=user.mascot or "parrot",
        band=course_band,
        local_only=user.kids_mode or user.age_band != "adult",
        focus=focus, weak_skill=weak_skill,
    )
    user = locked_row(session, User, User.id == user.id)
    badges = []
    item = _unlock(session, user, "chat", now_n)
    if item:
        badges.append(item)
    quests = _claim_daily(session, user, today, now_n)
    badges.extend(_sync_achievements(session, user, now_n))
    session.commit()
    result["usage"] = usage_view(session, user, now_n)
    result["unlocked_achievements"] = badges
    result["quests"] = quests
    result["user"] = serialize_user(session, user, now_n)
    return result


async def voice_turn(
    session: Session,
    user: User,
    *,
    scene: str,
    text: str,
    history: list[dict],
    now: datetime | None = None,
    recorded_language: str | None = None,
) -> dict:
    """One spoken turn. A slow model falls back so the reply can start quickly."""
    # The speech handler released its transaction while waiting for STT. Read
    # the current account under the same lock used to charge the turn.
    user_id = inspect(user).identity[0]
    user = locked_row(session, User, User.id == user_id)
    if user is None:
        raise ServiceError(401, "Нужно войти")
    if recorded_language is not None:
        if not user.consent_voice_at:
            raise ServiceError(403, "Для записи нужно согласие на обработку голоса")
        if user.language != recorded_language:
            raise ServiceError(409, "Язык изменился. Открой звонок заново.")
    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    script = scene_script(user.language, scene)
    if script is None:
        raise ServiceError(404, "Нет такой сцены")
    if len(text) > 400:
        raise ServiceError(400, "Слишком длинное сообщение")
    now_n = naive_utc(now)
    today = _today(user, now or datetime.now(timezone.utc))
    row = _usage(session, user, today)
    limit = None if is_premium(user, now_n) else 180
    used = int(row.call_seconds or 0)
    clean_history = []
    for item in (history or [])[-6:]:
        if not isinstance(item, dict):
            continue
        role = "assistant" if item.get("role") == "assistant" else "user"
        body = str(item.get("text") or "")[:240]
        if body.strip():
            clean_history.append({"role": role, "text": body})
    if not text.strip():
        session.commit()
        return {
            "reply": script["opening"],
            **({"translation": script["translation"]} if scene == "free" else {}),
            "correction": None,
            "hint_ru": "",
            "call_seconds": used,
            "call_limit": limit,
            "user": serialize_user(session, user, now_n),
        }
    if limit is not None and used >= limit:
        session.rollback()
        raise ServiceError(429, {
            "code": "call",
            "message": "Минуты на сегодня закончились. Завтра снова можно позвонить.",
            "call_seconds": used,
            "call_limit": limit,
        })
    row.call_seconds = used + 12 if limit is None else min(limit, used + 12)
    weak_skill = "" if scene == "free" else _tutor_skill(session, user)
    settings = get_settings()
    local = local_conversation_only(settings, kids_mode=user.kids_mode, age_band=user.age_band)
    # Only the model prompt reads this field. Local replies already use the
    # selected scene and skill, so avoid an extra database round trip per turn.
    course_band = resolve_band(user if local else course_pace.route(session, user))
    session.commit()
    mascot_name = MASCOTS.get(user.mascot, MASCOTS["parrot"])["name"]
    try:
        result = await asyncio.wait_for(
            chat_reply(
                settings,
                language=user.language,
                scene_id=scene,
                history=clean_history,
                user_text=text.strip(),
                mascot_name=mascot_name,
                mascot_id=user.mascot or "parrot",
                band=course_band, weak_skill=weak_skill,
                local_only=local, spoken=True,
            ),
            timeout=1.7,
        )
    except (asyncio.TimeoutError, KeyError):
        result = demo_reply(user.language, scene, clean_history, text.strip())
        if scene == "free":
            result["source"] = "fallback"
    from app.call_coach import translation
    return {
        "translation": result.get("translation") or translation(user.language, result.get("reply")),
        "study": result.get("study"),
        "reply": result.get("reply") or "",
        "correction": result.get("correction"),
        "hint_ru": result.get("hint_ru") or "",
        "source": result.get("source", "demo"),
        "call_seconds": row.call_seconds,
        "call_limit": limit,
        **({"user": serialize_user(session, user, now_n)} if recorded_language is None else {}),
    }


def leaderboard(session: Session, user: User, scope: str, now: datetime | None = None) -> dict:
    from app.ranking import weekly_board
    board = weekly_board(session, user, naive_utc(now), friends=scope == "friends")
    return {"scope": "friends" if scope == "friends" else "all", "entries": board}


def referrals_payload(session: Session, user: User) -> dict:
    settings = get_settings()
    username = settings.bot_username.lstrip("@")
    code = user.referral_code
    invited = session.scalars(select(User).where(User.referred_by_id == user.id)).all()
    rewards = session.scalars(select(ReferralReward).where(ReferralReward.referrer_id == user.id)).all()
    join_xp = sum(item.amount for item in rewards if item.kind == "join_xp")
    # Referee also got the same XP; the screen shows what the referrer earned.
    days = sum(item.amount for item in rewards if item.kind == "premium_days")
    paid_ids = {item.referee_id for item in rewards if item.kind == "premium_days"}
    return {
        "code": code,
        "link": f"https://t.me/{username}?start=ref_{code}",
        "app_link": f"https://t.me/{username}?startapp=ref_{code}",
        "join_xp": settings.referral_join_xp,
        "premium_days": settings.referral_premium_days,
        "invited": len(invited),
        "paid": len(paid_ids),
        "xp_earned": join_xp,
        "days_earned": days,
        "friends": [
            {
                "name": f"Участник {index}",
                "onboarded": bool(person.onboarded),
                "paid": person.id in paid_ids,
            }
            for index, person in enumerate(invited, 1)
        ],
    }


def admin_stats(session: Session, now: datetime | None = None) -> dict:
    now_n = naive_utc(now)
    msk = ZoneInfo("Europe/Moscow")
    local_now = datetime.now(timezone.utc).astimezone(msk) if now is None else (
        now.astimezone(msk) if now.tzinfo else now.replace(tzinfo=timezone.utc).astimezone(msk)
    )
    start = datetime.combine(local_now.date(), time.min, tzinfo=msk).astimezone(timezone.utc).replace(tzinfo=None)
    users = session.scalar(select(func.count()).select_from(User)) or 0
    active = session.scalar(
        select(func.count()).select_from(User).where(User.last_study_at.is_not(None), User.last_study_at >= start)
    ) or 0
    premium = session.scalar(
        select(func.count()).select_from(User).where(User.premium_until.is_not(None), User.premium_until > now_n)
    ) or 0
    from app.analytics import revenue
    totals = revenue(session)
    test_paid = session.scalar(select(func.count(Payment.id)).where(
        Payment.status == "paid", Payment.is_test.is_(True))) or 0
    return {
        "users": int(users),
        "active_today": int(active),
        "premium": int(premium),
        "revenue_rub": f"{totals['revenue_rub']:.2f}",
        "stars_received": totals["stars_received"],
        "test_paid": test_paid,
    }


def render_stats(stats: dict) -> str:
    return (
        "Yappo · статистика\n"
        f"Пользователи: {stats['users']}\n"
        f"Занимались сегодня: {stats['active_today']}\n"
        f"Premium: {stats['premium']}\n"
        f"Выручка: {stats['revenue_rub']} ₽\n"
        f"Тестовые оплаты: {stats['test_paid']}"
    )


async def start_checkout(session: Session, user: User, plan: str, *, web_return: bool = False) -> dict:
    settings = get_settings()
    if plan not in {"month", "year", "gift"}:
        raise ServiceError(400, "Неизвестный тариф")
    if not settings.rollypay_api_key and not (settings.demo_mode and settings.rollypay_test):
        return {
            "pay_url": "",
            "order_id": "",
            "test": False,
            "amount": settings.premium_year_rub if plan == "year" else settings.premium_month_rub,
            "plan": plan,
            "available": False,
            "message": "Оплата скоро заработает",
        }
    if settings.rollypay_api_key and is_demo_guest(user):
        raise ServiceError(403, "Войди в постоянный аккаунт перед оплатой.")
    payment = create_local_payment(session, user, plan, settings)
    if plan == "gift" and not payment.gift_code:
        from app.engagement import new_gift_code

        payment.gift_code = new_gift_code()
    if not settings.rollypay_api_key:
        payment.pay_url = "/premium?demo=1"
        payment.payment_id = "demo_" + payment.order_id
        session.commit()
        return {
            "pay_url": payment.pay_url,
            "order_id": payment.order_id,
            "test": True,
            "amount": payment.amount,
            "plan": payment.plan,
        }
    session.commit()
    try:
        data = await create_rollypay_payment(payment, user, settings, web_return=web_return)
    except Exception:
        payment.status = "error"
        session.commit()
        raise ServiceError(502, "Не удалось создать платёж. Попробуй ещё раз.") from None
    payment.pay_url = str(data.get("pay_url") or "")
    payment.payment_id = str(data.get("payment_id") or "")
    if not payment.pay_url.startswith("https://"):
        payment.status = "error"
        session.commit()
        raise ServiceError(502, "Платёжка не вернула ссылку на оплату.")
    session.commit()
    return {
        "pay_url": payment.pay_url,
        "order_id": payment.order_id,
        "payment_id": payment.payment_id,
        "test": payment.is_test,
        "amount": payment.amount,
        "plan": payment.plan,
    }


async def sync_checkout(session: Session, user: User, order_id: str = "") -> dict:
    """Check one owned order on return, or reconcile open RollyPay orders for restore."""
    if is_demo_guest(user):
        return {
            "state": "guest",
            "message": "Для проверки оплаты войди в аккаунт покупки.",
            "user": serialize_user(session, user),
        }
    settings = get_settings()
    owned = select(Payment).where(Payment.user_id == user.id, Payment.method == "rollypay")
    if order_id:
        named = session.scalar(owned.where(Payment.order_id == order_id))
        if named is None:
            return {"state": "unknown", "message": "Счёт в этом аккаунте не найден."}
        if named.status == "pending":
            try:
                await reconcile_payment(session, named, settings)
            except Exception:
                session.rollback()
            session.refresh(named)
            session.refresh(user)
        if named.status == "paid":
            state, message = "paid", "Оплата подтверждена."
        elif named.status in {"canceled", "expired", "error", "refunded", "chargeback", "failed"}:
            state, message = "failed", "Счёт закрыт."
        else:
            state, message = "waiting", "Ждём подтверждения оплаты."
        return {"state": state, "message": message, "order_id": named.order_id,
                "plan": named.plan, "user": serialize_user(session, user)}
    pending = list(session.scalars(owned.where(Payment.status == "pending").order_by(Payment.id.desc())))
    saw_paid = False
    saw_failed = False
    saw_waiting = False
    last_order = order_id
    for payment in pending:
        last_order = payment.order_id
        try:
            state = await reconcile_payment(session, payment, settings)
        except Exception:
            state = "pending"
        if state == "paid":
            saw_paid = True
        elif state == "failed":
            saw_failed = True
        else:
            saw_waiting = True
    session.refresh(user)
    if saw_paid:
        state, message = "paid", "Оплата подтверждена."
    elif saw_waiting:
        state, message = "waiting", "Ждём оплату."
    elif saw_failed:
        state, message = "failed", "Оплата не прошла."
    else:
        latest = session.scalar(select(Payment).where(Payment.user_id == user.id).order_by(Payment.id.desc()))
        if latest is None:
            state, message = "idle", "Нет открытого счёта."
        elif latest.status == "paid":
            state, message, last_order = "paid", "Оплата подтверждена.", latest.order_id
        elif latest.status in {"canceled", "expired", "error", "refunded", "chargeback"}:
            state, message, last_order = "failed", "Оплата не прошла.", latest.order_id
        else:
            state, message = "idle", "Нет открытого счёта."
    return {
        "state": state,
        "message": message,
        "order_id": last_order,
        "user": serialize_user(session, user),
    }
