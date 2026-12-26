"""Daily review and a short dialogue. Only the server scores the complete set."""
import json
from datetime import date, datetime, timedelta, timezone
from itertools import permutations
from random import Random, SystemRandom

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.course_workshop import DIALOGUES, TOPICS, daily_topic_index
from app.locking import locked_row
from app.models import DailyPractice, StudyCheck, UsageDay, User, XpEvent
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
    index = daily_topic_index(today)
    slug, title, _, question, follow_up = TOPICS[index]
    scripts = DIALOGUES[language]
    opening, model, reply, follow, closing, note = scripts[index]
    sep = "" if language == "zh" else " "
    choice(question, model.replace("|", sep), [row[1].replace("|", sep) for row in scripts],
           title + " · " + reply, opening)
    tasks.append(dict(id=f"{key}-3", kind="build", prompt=follow_up, context=reply, parts=follow.split("|"),
                      answer=follow.replace("|", sep), hint=note, scene=f"practice-{slug}", closing=closing))
    return tasks


def _personal_tasks(session, user, today):
    """Reuse only authored questions. Never import free text from the learner's word list."""
    tasks = daily_tasks(user.language, today)
    used = {task["prompt"] for task in tasks}
    history = session.scalars(select(DailyPractice).filter_by(user_id=user.id, language=user.language)
                              .where(DailyPractice.day < today, DailyPractice.day >= today - timedelta(days=14))
                              .order_by(DailyPractice.day.desc()))
    # Retire successful repeats. A later miss in a course check gets another chance.
    retired = {}
    offered = {}
    pending = []
    for day in history:
        for index, task in enumerate(json.loads(day.tasks)[:2]):
            if task.get("repeat"):
                offered.setdefault(task["prompt"], day.day)
            result = (day.first_result or "")[index:index+1]
            if result == "1":
                retired.setdefault(task["prompt"], day.day)
            elif result == "0" and task["prompt"] not in retired:
                pending.append(task)
    rows = session.execute(select(StudyCheck.questions, StudyCheck.started_at).where(
        StudyCheck.user_id == user.id, StudyCheck.node_id.startswith(user.language + "-"),
        StudyCheck.mistakes > 0).order_by(StudyCheck.started_at.desc()).limit(16))
    for raw, started in rows:
        check_day = _today(user, started.replace(tzinfo=timezone.utc))
        if check_day < today - timedelta(days=14):
            continue
        for q in json.loads(raw):
            if not q.get("_needs_review") or q.get("_review"):
                continue
            if q["prompt"] in retired and retired[q["prompt"]] >= check_day:
                continue
            pending.append(dict(prompt=q["prompt"], options=q["options"], context="",
                                answer=q["options"][q["key"]], hint=q["explanation"],
                                audio=q["card"][0] if q.get("card") else None, source="lesson"))
    # Keep one fresh warm-up. Give unseen mistakes priority and never open
    # consecutive days with the same repeat, even if yesterday was abandoned.
    for task in sorted(pending, key=lambda t: offered.get(t["prompt"], date.min)):
        if task["prompt"] in used or offered.get(task["prompt"]) == today - timedelta(days=1):
            continue
        tasks[0] = {**task, "kind": "choice", "id": tasks[0]["id"], "repeat": True}
        break
    return tasks


def _snapshot(session, user, today):
    # Caller holds the user lock. Connections, retries and newly completed lessons
    # cannot change the answer key for a set that has already been opened.
    row = session.get(DailyPractice, (user.id, user.language, today))
    if row is None:
        tasks = _personal_tasks(session, user, today)
        row = DailyPractice(user_id=user.id, language=user.language, day=today,
                            tasks=json.dumps(tasks, ensure_ascii=False))
        session.add(row)
        session.flush()
    return row


def daily_payload(user, now: datetime | None = None, *, session: Session | None = None) -> dict:
    if session is not None:
        user = locked_row(session, User, User.id == user.id)
    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    today = _today(user, now or datetime.now(timezone.utc))
    if session is None:
        tasks = daily_tasks(user.language, today)
    else:
        tasks = json.loads(_snapshot(session, user, today).tasks)
        session.commit()
    for task in tasks:
        for field in ("answer", "hint", "closing", "audio"):
            task.pop(field, None)
        SystemRandom().shuffle(task.get("options") or task["parts"])
    return dict(minutes=2, counts_toward_streak=True, uses_free_limit=False, tasks=tasks,
                language=user.language, topic=TOPICS[daily_topic_index(today)][1])


def finish_daily(session: Session, user, answers: dict | None, now: datetime | None = None) -> dict:
    user = locked_row(session, User, User.id == user.id)
    if not user.onboarded or not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    moment = now or datetime.now(timezone.utc)
    now_n = naive_utc(moment)
    today = _today(user, moment)
    snapshot = _snapshot(session, user, today)
    tasks = json.loads(snapshot.tasks)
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
                           ok=given == task["answer"], source=task.get("source"),
                           audio=task.get("audio") if task.get("source") else task["answer"]))
    correct = sum(row["ok"] for row in review)
    passed = correct >= 3
    if snapshot.first_result is None:
        snapshot.first_result = "".join("1" if item["ok"] else "0" for item in review)
    snapshot.passed = snapshot.passed or passed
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
                next_topic=TOPICS[daily_topic_index(today + timedelta(days=1))][1],
                scene=tasks[-1]["scene"], user=serialize_user(session, user, now_n))
