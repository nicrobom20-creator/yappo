"""Two-minute practice. It keeps the streak and does not spend a free lesson."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.phrase_bank import BANK
from app.services import ServiceError, _add_xp, _mark_studied, _today, serialize_user


def daily_tasks(language: str, today) -> list[dict]:
    bank = BANK.get(language) or BANK["en"]
    if len(bank) < 4:
        bank = BANK["en"]
    start = today.toordinal() % (len(bank) - 3)
    chosen = bank[start : start + 4]
    says = [item["say"] for item in bank]
    tasks = []
    for index, phrase in enumerate(chosen):
        if index == len(chosen) - 1:
            tasks.append({
                "id": f"d{index}",
                "kind": "build",
                "prompt": phrase["ru"],
                "parts": list(phrase["parts"]),
                "answer": phrase["say"],
            })
            continue
        options = [phrase["say"]]
        for other in says:
            if other != phrase["say"] and other not in options:
                options.append(other)
            if len(options) == 4:
                break
        shift = (today.toordinal() + index) % len(options)
        options = options[shift:] + options[:shift]
        tasks.append({
            "id": f"d{index}",
            "kind": "choice",
            "prompt": phrase["ru"],
            "options": options,
            "answer": phrase["say"],
        })
    return tasks


def daily_payload(user, now: datetime | None = None) -> dict:
    if not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    today = _today(user, now or datetime.now(timezone.utc))
    return {
        "minutes": 2,
        "counts_toward_streak": True,
        "uses_free_limit": False,
        "tasks": daily_tasks(user.language, today),
    }


def finish_daily(session: Session, user, answers: dict | None, now: datetime | None = None) -> dict:
    """Score the short set, keep the streak, and leave the free lesson counter alone."""
    from app.models import UsageDay, XpEvent

    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    moment = now or datetime.now(timezone.utc)
    now_n = naive_utc(moment)
    today = _today(user, moment)
    tasks = daily_tasks(user.language, today)
    given = answers or {}
    correct = 0
    for task in tasks:
        heard = str(given.get(task["id"]) or "").strip()
        if heard == task["answer"]:
            correct += 1
    reason = f"daily:{today.isoformat()}"
    already = session.scalar(select(XpEvent.id).where(XpEvent.user_id == user.id, XpEvent.reason == reason))
    gained = 0
    if already is None:
        gained = 4 + correct
        _add_xp(session, user, gained, reason, now_n)
    before = session.scalar(select(UsageDay).where(UsageDay.user_id == user.id, UsageDay.day == today))
    lessons_before = int(before.lessons) if before is not None else 0
    _mark_studied(user, now_n, today)
    session.commit()
    after = session.scalar(select(UsageDay).where(UsageDay.user_id == user.id, UsageDay.day == today))
    lessons_after = int(after.lessons) if after is not None else 0
    return {
        "correct": correct,
        "total": len(tasks),
        "xp": gained,
        "counted_for_streak": True,
        "lessons_today": lessons_after,
        "used_free_lesson": lessons_after != lessons_before,
        "user": serialize_user(session, user, now_n),
    }
