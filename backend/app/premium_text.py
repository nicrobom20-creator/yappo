"""Premium countdown copy and which renewal reminder is due."""

import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

MONTHS = ("янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек")

REMINDER_COPY = {
    "d3": (
        "Premium с тобой ещё три дня. Если хочешь и дальше без дневных лимитов — "
        "продли заранее, серия не оборвётся."
    ),
    "d2": "Послезавтра Premium закроется. Продлить можно за минуту, та же карта.",
    "d1": "Завтра Premium закончится. Успеешь продлить сегодня — и город останется открытым.",
    "ended": "Premium закончился. Снова три урока в день. Хочешь вернуть безлимит — кнопка ниже.",
}


def ru_plural(count: int, one: str, few: str, many: str) -> str:
    number = abs(int(count))
    if 11 <= number % 100 <= 14:
        word = many
    else:
        last = number % 10
        if last == 1:
            word = one
        elif 2 <= last <= 4:
            word = few
        else:
            word = many
    return f"{number} {word}"


def ru_days(count: int) -> str:
    return ru_plural(count, "день", "дня", "дней")


def ru_hours(count: int) -> str:
    return ru_plural(count, "час", "часа", "часов")


def _zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "Europe/Moscow")
    except Exception:
        return ZoneInfo("Europe/Moscow")


def as_utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def local_date(moment: datetime, timezone_name: str | None):
    return as_utc(moment).astimezone(_zone(timezone_name)).date()


def short_until(until: datetime | None, timezone_name: str | None) -> str:
    if until is None:
        return ""
    local = as_utc(until).astimezone(_zone(timezone_name))
    return f"{local.day} {MONTHS[local.month - 1]}"


def premium_snapshot(until: datetime | None, now: datetime, timezone_name: str | None) -> dict:
    """Whole days left, or hours when less than a day remains."""
    if until is None or until <= now:
        return {"days_left": None, "hours_left": None, "premium_left": "", "premium_until_label": ""}
    seconds = (until - now).total_seconds()
    label = short_until(until, timezone_name)
    if seconds < 86400:
        hours = max(1, math.ceil(seconds / 3600))
        return {
            "days_left": 0,
            "hours_left": hours,
            "premium_left": f"осталось {ru_hours(hours)}",
            "premium_until_label": label,
        }
    days = int(seconds // 86400)
    return {
        "days_left": days,
        "hours_left": None,
        "premium_left": f"осталось {ru_days(days)}",
        "premium_until_label": label,
    }


def reminder_kind(now: datetime, until: datetime | None, timezone_name: str | None) -> str | None:
    """d3, d2, d1 on the three days before expiry, ended once it has passed that day.

    A later premium_until falls outside this window and returns nothing.
    """
    if until is None:
        return None
    days = (local_date(until, timezone_name) - local_date(now, timezone_name)).days
    if days == 3:
        return "d3"
    if days == 2:
        return "d2"
    if days == 1:
        return "d1"
    if days == 0 and now >= until:
        return "ended"
    return None


def reminder_text(kind: str) -> str:
    return REMINDER_COPY.get(kind, "")
