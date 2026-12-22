"""Daily review and a short dialogue. Only the server scores the complete set."""
from datetime import datetime, timezone
from itertools import permutations
from random import Random, SystemRandom

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.course_workshop import DIALOGUES, TOPICS
from app.locking import locked_row
from app.models import UsageDay, User, XpEvent
from app.phrase_bank import BANK
from app.services import ServiceError, _add_xp, _mark_studied, _today, serialize_user


def daily_tasks(language: str, today) -> list[dict]:
    bank = BANK.get(language)
    if not bank or language not in DIALOGUES:
        raise ServiceError(400, "Сначала выбери язык")
    # Keep the set stable for reconnects. Only public ordering is randomized on each GET.
    day = today.toordinal()
    key = f"{language}-{today.isoformat()}"
    rng = Random(key)
    tasks = []

    def choice(prompt, answer, pool, hint, context=""):
        others = sorted(set(pool) - {answer})
        options = [answer, *rng.sample(others, 3)]
        rng.shuffle(options)
        tasks.append(dict(id=f"{key}-{len(tasks)}", kind="choice", prompt=prompt,
                          context=context, options=options, answer=answer, hint=hint))

    for offset in (0, 3):
        item = bank[(day * 2 + offset) % len(bank)]
        pool = [row["say"] for row in bank if row["ru"] != item["ru"]]
        choice(item["ru"], item["say"], pool, item.get("hint", ""))
    index = day % len(TOPICS)
    slug, title, _, question, follow_up = TOPICS[index]
    scripts = DIALOGUES[language]
    opening, model, reply, follow, closing, note = scripts[index]
    sep = "" if language == "zh" else " "
    choice(question, model.replace("|", sep), [row[1].replace("|", sep) for row in scripts],
           title + " · " + reply, opening)
    tasks.append(dict(id=f"{key}-3", kind="build", prompt=follow_up, context=reply, parts=follow.split("|"),
                      answer=follow.replace("|", sep), hint=note, scene=f"practice-{slug}", closing=closing))
    return tasks


def daily_payload(user, now: datetime | None = None) -> dict:
    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    today = _today(user, now or datetime.now(timezone.utc))
    tasks = daily_tasks(user.language, today)
    for task in tasks:
        for field in ("answer", "hint", "closing"):
            task.pop(field, None)
        SystemRandom().shuffle(task.get("options") or task["parts"])
    return dict(minutes=2, counts_toward_streak=True, uses_free_limit=False, tasks=tasks,
                language=user.language, topic=TOPICS[today.toordinal() % len(TOPICS)][1])


def finish_daily(session: Session, user, answers: dict | None, now: datetime | None = None) -> dict:
    user = locked_row(session, User, User.id == user.id)
    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    moment = now or datetime.now(timezone.utc)
    now_n = naive_utc(moment)
    today = _today(user, moment)
    tasks = daily_tasks(user.language, today)
    if not answers or set(answers) != {task["id"] for task in tasks}:
        raise ServiceError(409, "Нужны все ответы за сегодня. Обнови тренировку.")
    review = []
    for task in tasks:
        given = answers[task["id"]].strip()
        if task["kind"] == "choice":
            valid = given in task["options"]
        else:
            # Only permutations of the authored chunks are accepted.
            sep = "" if user.language == "zh" else " "
            valid = given in {sep.join(order) for order in permutations(task["parts"])}
        if not valid:
            raise ServiceError(400, "Выбери вариант из задания")
        review.append(dict(prompt=task["prompt"], answer=task["answer"], given=given, hint=task["hint"],
                           ok=given == task["answer"]))
    correct = sum(row["ok"] for row in review)
    passed = correct >= 3
    reason = f"daily:{today.isoformat()}"
    already = session.scalar(select(XpEvent.id).where(XpEvent.user_id == user.id, XpEvent.reason == reason))
    gained = 0
    if passed and already is None:
        gained = 4 + correct
        _add_xp(session, user, gained, reason, now_n)
        _mark_studied(user, now_n, today)
    lessons = session.scalar(select(UsageDay.lessons).where(UsageDay.user_id == user.id, UsageDay.day == today))
    session.commit()
    return dict(correct=correct, total=len(tasks), xp=gained, counted_for_streak=passed or already is not None,
                lessons_today=lessons or 0, used_free_lesson=False, review=review,
                next_topic=TOPICS[(today.toordinal() + 1) % len(TOPICS)][1],
                scene=tasks[-1]["scene"], user=serialize_user(session, user, now_n))
