"""Pet, streak shield, mistakes, gifts and the subscription screen.

Audio from speech recognition is not written here or in speech.py: it is
transcribed and dropped. Consent text can keep saying the recording is not stored.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.config import get_settings
from app.locking import locked_row
from app.models import Mistake, Payment, TripStop, UsageDay, User, WordCard, XpEvent
from app.reminders import local_today

SHIELD_COST = 30
PREMIUM_SHIELDS = 2
FREE_CALL_SECONDS = 180

STAGES = (
    (0, "egg", "Яйцо", "Птенца"),
    (3, "chick", "Птенец", "Подростка"),
    (8, "teen", "Подросток", "Капитана"),
    (16, "captain", "Капитан", ""),
)

RESCUE_STEPS = (
    {
        "prompt": "Официант ждёт. Как сказать «мне, пожалуйста, чай»?",
        "options": ["A tea, please.", "Tea me now.", "I tea."],
        "answer": 0,
    },
    {
        "prompt": "На контроле. Как отдать паспорт?",
        "options": ["Here is my passport.", "Passport me give.", "My document no."],
        "answer": 0,
    },
    {
        "prompt": "В отеле. Как спросить про завтрак?",
        "options": ["What time is breakfast?", "Breakfast when clock?", "Food morning?"],
        "answer": 0,
    },
    {
        "prompt": "Как попрощаться, если всё хорошо?",
        "options": ["Thank you, have a good day.", "Good no.", "Bye money."],
        "answer": 0,
    },
)

_MONTHS = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)
_WEEK = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


def _service_error():
    from app.services import ServiceError

    return ServiceError


def _zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "Europe/Moscow")
    except Exception:
        return ZoneInfo("Europe/Moscow")


def _local(user: User, now: datetime) -> datetime:
    moment = now if now.tzinfo else now.replace(tzinfo=ZoneInfo("UTC"))
    return moment.astimezone(_zone(user.timezone))


def ru_date(moment: datetime | None) -> str:
    if moment is None:
        return ""
    return f"{moment.day} {_MONTHS[moment.month - 1]} {moment.year}"


def _stage(days: int) -> tuple[int, str, str, str, int]:
    current = STAGES[0]
    index = 0
    for i, row in enumerate(STAGES):
        if days >= row[0]:
            current = row
            index = i
    if index + 1 < len(STAGES):
        nxt = STAGES[index + 1]
        left = max(0, nxt[0] - days)
        nxt_name = current[3]
    else:
        left = 0
        nxt_name = ""
    return index, current[1], current[2], nxt_name, left


def tick_pet(user: User, today) -> None:
    if user.pet_since is None:
        user.pet_since = today
    if user.pet_tick == today:
        return
    previous = user.pet_tick
    if previous is not None:
        gap = max(1, (today - previous).days)
        drop = min(gap, 3)
        user.pet_joy = max(8, int(user.pet_joy or 0) - 14 * drop)
        user.pet_full = max(6, int(user.pet_full or 0) - 16 * drop)
        user.pet_energy = max(10, int(user.pet_energy or 0) - 10 * drop)
    user.pet_tick = today


def pet_misses(user: User, today) -> bool:
    if user.last_study_date is None:
        return False
    return user.last_study_date < today - timedelta(days=1)


def pet_view(user: User, today) -> dict:
    tick_pet(user, today)
    days = max(0, (today - (user.pet_since or today)).days)
    index, code, title, nxt, left = _stage(days)
    missed = pet_misses(user, today)
    if missed:
        line = "Я скучал! Позанимаемся 2 минуты?"
    elif int(user.pet_full or 0) < 40:
        line = "Крекер бы сейчас не помешал."
    else:
        line = "Я рядом. Позанимаемся 2 минуты?"
    return {
        "code": code,
        "title": title,
        "stage": index,
        "joy": int(user.pet_joy or 0),
        "full": int(user.pet_full or 0),
        "energy": int(user.pet_energy or 0),
        "crackers": int(user.crackers or 0),
        "friendship": index + 1,
        "next_title": nxt,
        "days_to_next": left,
        "missed": missed,
        "line": line,
        "days": days,
    }


def grant_cracker(user: User, today) -> None:
    tick_pet(user, today)
    user.crackers = int(user.crackers or 0) + 1
    user.pet_joy = min(100, int(user.pet_joy or 0) + 6)
    user.pet_energy = min(100, int(user.pet_energy or 0) + 8)


def feed_pet(user: User, today) -> dict:
    ServiceError = _service_error()
    tick_pet(user, today)
    if int(user.crackers or 0) < 1:
        raise ServiceError(400, "Крекеры кончились. Они приходят за урок.")
    user.crackers = int(user.crackers or 0) - 1
    user.pet_full = min(100, int(user.pet_full or 0) + 28)
    user.pet_joy = min(100, int(user.pet_joy or 0) + 14)
    user.pet_energy = min(100, int(user.pet_energy or 0) + 6)
    return pet_view(user, today)


def in_rescue_window(user: User, now: datetime) -> bool:
    if int(user.streak or 0) <= 0:
        return False
    local = _local(user, now)
    today = local.date()
    if user.last_study_date == today or user.shield_on == today:
        return False
    if user.last_study_date is not None and user.last_study_date < today - timedelta(days=1):
        return False
    return local.hour >= 21


def shield_snapshot(session: Session, user: User, now: datetime) -> dict:
    from app.services import is_premium

    local = _local(user, now)
    month = f"{local.year}-{local.month:02d}"
    used = int(user.shield_used or 0) if (user.shield_month or "") == month else 0
    premium = is_premium(user, naive_utc(now))
    free_left = max(0, PREMIUM_SHIELDS - used) if premium else 0
    return {
        "open": in_rescue_window(user, now),
        "streak": int(user.streak or 0),
        "cost": SHIELD_COST,
        "coins": int(user.coins or 0),
        "free_left": free_left,
        "premium": premium,
        "held_today": user.shield_on == local.date() or user.last_study_date == local.date(),
    }


def _roll_shield_month(user: User, today) -> None:
    month = f"{today.year}-{today.month:02d}"
    if (user.shield_month or "") != month:
        user.shield_month = month
        user.shield_used = 0


def buy_shield(session: Session, user: User, now: datetime | None = None) -> dict:
    from app.services import is_premium

    ServiceError = _service_error()
    moment = now or datetime.now(ZoneInfo("UTC"))
    today = local_today(user.timezone, moment)
    if int(user.streak or 0) <= 0:
        raise ServiceError(400, "Серии ещё нет — щит не к чему прикрывать.")
    if user.last_study_date == today or user.shield_on == today:
        raise ServiceError(400, "Сегодня серия уже в безопасности.")
    if user.last_study_date is not None and user.last_study_date < today - timedelta(days=1):
        raise ServiceError(400, "Серия уже прервалась. Щит держит только сегодняшний день.")
    _roll_shield_month(user, today)
    premium = is_premium(user, naive_utc(moment))
    if premium and int(user.shield_used or 0) < PREMIUM_SHIELDS:
        user.shield_used = int(user.shield_used or 0) + 1
        paid = 0
    else:
        if int(user.coins or 0) < SHIELD_COST:
            raise ServiceError(402, f"Нужно {SHIELD_COST} звёзд. Они приходят за уроки и игры.")
        user.coins = int(user.coins or 0) - SHIELD_COST
        paid = SHIELD_COST
    user.shield_on = today
    user.last_study_date = today
    session.commit()
    return {"paid": paid, "shield": shield_snapshot(session, user, moment), "user_coins": int(user.coins or 0)}


def rescue_steps() -> dict:
    return {"minutes": 2, "steps": [dict(step) for step in RESCUE_STEPS]}


def note_mistake(session: Session, user: User, phrase: str, translation: str = "") -> None:
    text = " ".join((phrase or "").split())[:180]
    if len(text) < 2:
        return
    back = " ".join((translation or "").split())[:180]
    row = session.scalar(select(Mistake).where(Mistake.user_id == user.id, Mistake.phrase == text))
    now = naive_utc()
    if row is None:
        session.add(Mistake(user_id=user.id, phrase=text, translation=back, misses=1, last_at=now))
    else:
        row.misses = int(row.misses or 0) + 1
        row.last_at = now
        if back:
            row.translation = back
    session.commit()


def mistake_tray(session: Session, user: User, limit: int = 5) -> list[dict]:
    rows = session.scalars(
        select(Mistake)
        .where(Mistake.user_id == user.id, Mistake.misses > 0)
        .order_by(Mistake.misses.desc(), Mistake.last_at.desc())
        .limit(limit)
    ).all()
    return [
        {"phrase": row.phrase, "translation": row.translation or "", "misses": int(row.misses or 0)}
        for row in rows
    ]


def grade_mistake(session: Session, user: User, phrase: str, ok: bool) -> None:
    text = " ".join((phrase or "").split())[:180]
    row = session.scalar(select(Mistake).where(Mistake.user_id == user.id, Mistake.phrase == text))
    if row is None:
        return
    if ok:
        row.misses = max(0, int(row.misses or 0) - 1)
    else:
        row.misses = int(row.misses or 0) + 1
    row.last_at = naive_utc()
    session.commit()


def week_dots(session: Session, user: User, today) -> dict:
    start = today - timedelta(days=6)
    # XP events use the learner's local day, including practice without a paid lesson.
    dates = [start + timedelta(days=offset) for offset in range(7)]
    reasons = {f"daily:{day.isoformat()}": day for day in dates}
    practiced = {reasons[reason] for reason in session.scalars(
        select(XpEvent.reason).where(XpEvent.user_id == user.id, XpEvent.reason.in_(list(reasons)))
    )}
    studied = set(session.scalars(select(UsageDay.day).where(
        UsageDay.user_id == user.id, UsageDay.day.between(start, today), UsageDay.lessons > 0
    ))) | practiced
    studied.update(session.scalars(select(TripStop.day).where(
        TripStop.user_id == user.id, TripStop.day.between(start, today)
    )))
    if user.last_study_date in dates:
        studied.add(user.last_study_date)
    dots = [{"label": _WEEK[day.weekday()], "done": day in studied, "today": day == today} for day in dates]
    return {"days": dots, "done": len(studied), "total": 7, "daily_done": today in practiced}


def words_learned(session: Session, user: User) -> int:
    return int(session.scalar(select(func.count()).select_from(WordCard).where(WordCard.user_id == user.id)) or 0)


def home_extra(session: Session, user: User, now: datetime | None = None) -> dict:
    moment = now or datetime.now(ZoneInfo("UTC"))
    today = local_today(user.timezone, moment)
    # pet_view advances the clock. A read of /me or a response after commit
    # must not dirty the ORM user and trigger an UPDATE during later queries.
    snapshot = User(pet_since=user.pet_since, pet_tick=user.pet_tick, pet_full=user.pet_full,
                    pet_joy=user.pet_joy, pet_energy=user.pet_energy, crackers=user.crackers,
                    last_study_date=user.last_study_date)
    return {
        "pet": pet_view(snapshot, today),
        "shield": shield_snapshot(session, user, moment),
        "week": week_dots(session, user, today),
        "words": words_learned(session, user),
        "autorenew": False if user.autorenew is False else True,
        "age_band": user.age_band or "",
        "subscription": subscription_view(session, user, moment),
    }


def subscription_view(session: Session, user: User, now: datetime | None = None) -> dict:
    from app.services import is_premium

    moment = naive_utc(now)
    settings = get_settings()
    active = is_premium(user, moment)
    latest = session.scalar(
        select(Payment)
        .where(Payment.user_id == user.id, Payment.status == "paid", Payment.plan.in_(("month", "year")))
        .order_by(Payment.id.desc())
    )
    plan = (latest.plan if latest else "") or ""
    method = (latest.method if latest else "") or ""
    month_rub = int(float(settings.premium_month_rub))
    year_rub = int(float(settings.premium_year_rub))
    if plan == "year":
        price = f"{year_rub:,} ₽ в год".replace(",", " ")
        renews = False
    else:
        price = f"{month_rub} ₽ в месяц"
        renews = active and method == "stars" and plan == "month" and user.autorenew is not False
    if method == "stars":
        pay = "Telegram Stars"
    elif method:
        pay = "Карта или СБП"
    else:
        pay = ""
    until = user.premium_until if active else None
    return {
        "active": active,
        "plan": plan,
        "price": price,
        "method": pay,
        "autorenew": bool(renews),
        "until": until.isoformat() if until else None,
        "until_label": ru_date(until),
        "year_rub": year_rub,
        "month_rub": month_rub,
        "year_save": max(0, month_rub * 12 - year_rub),
        "can_upgrade": bool(active and plan != "year"),
    }


def new_gift_code() -> str:
    import secrets

    return secrets.token_hex(4)


async def cancel_autorenew(session: Session, user: User) -> dict:
    """Stop future Stars charges. Access stays until premium_until."""
    ServiceError = _service_error()
    from app.services import is_real_telegram
    from app.stars import telegram_api

    payment = session.scalar(
        select(Payment)
        .where(
            Payment.user_id == user.id,
            Payment.status == "paid",
            Payment.method == "stars",
            Payment.plan == "month",
            Payment.charge_id.is_not(None),
        )
        .order_by(Payment.id.desc())
    )
    settings = get_settings()
    if payment is not None and payment.charge_id and is_real_telegram(user) and (settings.bot_token or "").strip():
        await telegram_api(
            settings.bot_token,
            "editUserStarSubscription",
            {
                "user_id": int(user.telegram_id),
                "telegram_payment_charge_id": payment.charge_id,
                "is_canceled": True,
            },
        )
    elif payment is not None and payment.charge_id and is_real_telegram(user) and not (settings.bot_token or "").strip():
        raise ServiceError(503, "Отмена в Telegram сейчас недоступна. Напиши в поддержку.")
    user.autorenew = False
    session.commit()
    return subscription_view(session, user)


def claim_gift(session: Session, user: User, code: str, now: datetime | None = None) -> dict:
    from app.gamification import extend_premium
    from app.services import serialize_user

    ServiceError = _service_error()
    token = (code or "").strip().lower()
    if not token:
        raise ServiceError(400, "Нет кода подарка")
    # Match the refund lock order. Two simultaneous claims must not both
    # observe an unused gift, or race a refund for the same payment.
    payment = locked_row(session, Payment, Payment.gift_code == token)
    if payment is None or payment.status != "paid" or (payment.plan or "") != "gift":
        raise ServiceError(404, "Подарок не найден или ещё не оплачен")
    if payment.gift_claimed_by:
        raise ServiceError(409, "Этот подарок уже забрали")
    if payment.user_id == user.id:
        raise ServiceError(400, "Это твой подарок — отправь ссылку другу")
    user = locked_row(session, User, User.id == user.id)
    if user is None:
        raise ServiceError(401, "Нужно войти")
    moment = naive_utc(now)
    user.premium_until = extend_premium(user.premium_until, payment.days or 30, moment)
    payment.gift_claimed_by = user.id
    session.commit()
    return {"user": serialize_user(session, user, moment), "days": payment.days or 30}


def call_limit_seconds(premium: bool) -> int | None:
    if premium:
        return None
    return FREE_CALL_SECONDS
