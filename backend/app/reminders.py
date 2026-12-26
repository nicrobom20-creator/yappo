from dataclasses import dataclass
from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

from app.content import LANGUAGES, MASCOTS
from app.course_workshop import DECISIONS, DIALOGUES, TOPICS, daily_topic_index


def is_reminder_due(
    *,
    reminder_time: str | None,
    timezone: str | None,
    last_study_date,
    last_reminder_date,
    now: datetime,
) -> bool:
    """True when the local clock has passed the chosen time, the user has not
    studied today, and we have not already reminded them today.
    """
    if not reminder_time or ":" not in reminder_time:
        return False
    try:
        hour_s, minute_s = reminder_time.split(":", 1)
        hour, minute = int(hour_s), int(minute_s)
    except ValueError:
        return False
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return False
    tz_name = timezone or "Europe/Moscow"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("Europe/Moscow")
    if now.tzinfo is None:
        now = now.replace(tzinfo=ZoneInfo("UTC"))
    local = now.astimezone(tz)
    if (local.hour, local.minute) < (hour, minute):
        return False
    if last_study_date == local.date():
        return False
    if last_reminder_date == local.date():
        return False
    return True


def local_today(timezone: str | None, now: datetime):
    tz_name = timezone or "Europe/Moscow"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("Europe/Moscow")
    if now.tzinfo is None:
        now = now.replace(tzinfo=ZoneInfo("UTC"))
    return now.astimezone(tz).date()


def streak_is_at_risk(
    *,
    streak: int,
    last_study_date,
    last_ping,
    timezone: str | None,
    now: datetime,
) -> bool:
    """Evening ping, once, if today's lesson has not happened and a streak exists."""
    if streak <= 0:
        return False
    today = local_today(timezone, now)
    if last_study_date == today or last_ping == today:
        return False
    tz_name = timezone or "Europe/Moscow"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("Europe/Moscow")
    moment = now if now.tzinfo else now.replace(tzinfo=ZoneInfo("UTC"))
    return moment.astimezone(tz).hour >= 19


@dataclass(frozen=True)
class StudyNote:
    html: str
    button: str
    path: str


def reminder_text(mascot: str, goal: int) -> str:
    name = MASCOTS.get(mascot, MASCOTS["parrot"])["name"]
    return f"{name} приглашает на занятие. Твоя цель на день — {goal} мин."


def study_note(user, today: date, *, evening: bool, review: bool) -> StudyNote:
    """Preview authored material only. Private notes never go to the lock screen."""
    language = user.language
    if language not in DIALOGUES or language not in LANGUAGES:
        return StudyNote(escape(reminder_text(user.mascot, user.daily_goal)), "Открыть Yappo", "")
    if evening:
        from app.engagement import rescue_steps

        lesson = rescue_steps(language, day=today.isoformat(), user_id=user.id)
        first = lesson["steps"][0]
        return StudyNote(
            f"<b>Два диалога · {lesson['minutes']} мин</b>\n"
            f"<blockquote>{escape(first['context'])}</blockquote>\n"
            f"Твоя реплика — «{escape(first['prompt'])}»",
            "Начать диалог", "/rescue",
        )
    if review:
        return StudyNote(
            "<b>Время повторить</b>\nВспомни, что значат знакомые фразы. Отметь те, которые уже знаешь.",
            "Открыть карточки", "/mistakes",
        )
    index = daily_topic_index(today)
    slug, title, *_ = TOPICS[index]
    opening = DIALOGUES[language][index][0]
    task = DECISIONS[slug][0]
    return StudyNote(
        f"<b>{escape(LANGUAGES[language]['name'])} · {escape(title)}</b>\n"
        f"<blockquote>{escape(opening)}</blockquote>\n{escape(task)}",
        "Начать практику", "/daily",
    )
