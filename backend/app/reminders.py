from datetime import datetime
from zoneinfo import ZoneInfo

from app.content import MASCOTS

REMINDER_LINES = {
    "parrot": (
        "Эй, это Яппо! Крылья уже размял, а тебя сегодня ещё не было. "
        "Цель — {goal} минут. Открой испытание: город станет ближе с одной фразы."
    ),
    "bunny": (
        "Мими на связи. Мне любопытно, какое слово ты скажешь сегодня первым. "
        "Мы ещё не занимались, а цель — {goal} минут. Заглянешь?"
    ),
    "bear": (
        "Бруно уже на тропе. Новый город сам не откроется, а сегодняшние {goal} минут "
        "ещё впереди. Надень рюкзак — и пойдём."
    ),
    "fox": (
        "Рыжик шепчет: карта без тебя скучает. Сегодня ещё ни шага, а цель — {goal} минут. "
        "Поймаем одну фразу?"
    ),
    "cat": (
        "Нора отложила книгу. Тихий факт: серия пропадёт, если пропустить день. "
        "Нам хватит {goal} минут. Я подожду на первой странице."
    ),
}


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


def streak_ping_text(streak: int) -> str:
    word = "день" if streak % 10 == 1 and streak % 100 != 11 else "дня" if streak % 10 in {2, 3, 4} and streak % 100 not in {12, 13, 14} else "дней"
    return f"Серия {streak} {word} оборвётся к полуночи, если сегодня не зайти. Один короткий урок её удержит."


def parrot_daily_text(streak: int, today) -> str:
    """One playful line for the day. The date picks it, so a retry stays the same."""
    n = max(0, int(streak or 0))
    if n <= 0:
        streak_line = "Серия ещё не началась — сегодня её легко открыть."
    else:
        word = "день" if n % 10 == 1 and n % 100 != 11 else "дня" if n % 10 in {2, 3, 4} and n % 100 not in {12, 13, 14} else "дней"
        streak_line = f"Серия {n} {word}. Жалко ронять из-за пары минут."
    line = PARROT_DAILY[today.toordinal() % len(PARROT_DAILY)]
    return f"Яппо: {line} {streak_line}"


PARROT_DAILY = (
    "Я уже на подоконнике и делаю вид, что не жду.",
    "Крыло размял. Осталось два слова, не подвиг.",
    "Если зайти сейчас, город не успеет соскучиться.",
    "Я тут придумал шутку. Она работает, только если ты зайдёшь.",
    "Никакой зубрёжки. Одна живая фраза, и я отстаю.",
    "Час пик у Оливера. Без тебя он несёт не тот напиток.",
    "Я могу подождать. Серия — нет, она обидчивая.",
)


def reminder_text(mascot: str, goal: int) -> str:
    template = REMINDER_LINES.get(mascot) or REMINDER_LINES["parrot"]
    name = MASCOTS.get(mascot, MASCOTS["parrot"])["name"]
    return template.format(goal=goal, name=name)
