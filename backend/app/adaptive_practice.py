"""One resumable English practice per learner. Grade submitted answers on the server."""
import json
import random
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adaptive import SKILL_RU, assemble_lesson, mark_lesson_seen, record_answer
from app.content_bank import BANK, BY_ID
from app.locking import locked_row
from app.models import LessonRun, User
from app.services import ServiceError

PRACTICE = "adaptive-next"


def _english(session: Session, user: User) -> None:
    locked_row(session, User, User.id == user.id)
    if user.language != "en" or not user.onboarded:
        raise ServiceError(403, "Тренировка доступна в курсе английского")


def _tasks(steps: list[dict]) -> list[dict]:
    tasks = []
    for step in steps:
        item = BY_ID.get(step["item_id"])
        if not item:
            continue
        kind = step["type"]
        prompt = item["ru"]
        if kind == "build":
            choices = list(step["answer"])
            random.shuffle(choices)
            answer = step["answer"]
        elif kind == "cloze" and item["gap_answer"] and item["gap_answer"] in step["options"]:
            prompt = item["gap"] + " · " + item["ru"]
            choices = list(dict.fromkeys(step["options"]))
            answer = item["gap_answer"]
        elif kind == "fix" and item["wrong"] and item["wrong"] != item["en"]:
            choices = [item["en"], item["wrong"]]
            answer = item["en"]
        elif kind == "blitz":
            prompt = item["en"]
            choices = list(dict.fromkeys(pair["right"] for pair in step["pairs"]))
            answer = item["ru"]
        else:
            if kind not in ("dialogue", "listen"):
                kind = "choice"
            choices = [item["en"]] + random.sample(list(dict.fromkeys(
                row["en"] for row in BANK if row["cefr"] == item["cefr"] and row["ru"] != item["ru"]
                and row["en"] != item["en"])), 3)
            answer = item["en"]
        if len(choices) < 2:
            continue
        random.shuffle(choices)
        tasks.append(dict(id=secrets.token_urlsafe(12), type=kind, prompt=prompt,
                          choices=choices, answer=answer, step=step["id"], phrase=item["en"],
                          explanation=item["explain"], skill=step["skill"], level=item["cefr"]))
    return tasks


def next_practice(session: Session, user: User) -> dict:
    _english(session, user)
    run = session.scalar(select(LessonRun).where(LessonRun.user_id == user.id, LessonRun.lesson_key == PRACTICE))
    data = json.loads(run.payload) if run and run.payload else {}
    if not data.get("practice") or data.get("finished"):
        if run and data.get("finished"):
            run.payload = ""
        data = assemble_lesson(session, user, PRACTICE)
        run = session.scalar(select(LessonRun).where(LessonRun.user_id == user.id, LessonRun.lesson_key == PRACTICE))
        data["practice"] = _tasks(data["steps"])
        if not data["practice"]:
            raise ServiceError(503, "Не удалось собрать тренировку")
        data["attempt"] = secrets.token_urlsafe(12)
        run.payload = json.dumps(data, ensure_ascii=False)
    steps = []
    for task in data["practice"]:
        if "graded" in task:
            continue
        public = {key: task[key] for key in ("id", "type", "prompt", "choices")}
        public["skill"] = SKILL_RU.get(task.get("skill"),"Практика")
        public["level"] = task.get("level",data["cefr"])
        if task["type"] == "listen":
            public["audio"] = task["phrase"]
        steps.append(public)
    session.commit()
    return dict(id=data["attempt"], steps=steps, total=len(data["practice"]), cefr=data["cefr"],
                language="en", adaptive=True, xp=0)


def grade(session: Session, user: User, attempt: str, step_id: str, answer: str | list[str], hinted: bool = False) -> dict:
    _english(session, user)
    run = session.scalar(select(LessonRun).where(LessonRun.user_id == user.id, LessonRun.lesson_key == PRACTICE))
    data = json.loads(run.payload) if run and run.payload else {}
    if not attempt or data.get("attempt") != attempt:
        raise ServiceError(409, "Тренировка изменилась. Открой её снова")
    tasks = data["practice"]
    task = next((t for t in tasks if t["id"] == step_id), None)
    if task is None:
        raise ServiceError(400, "Нет такого задания")
    if "graded" in task:
        return task["graded"]
    if task is not next(t for t in tasks if "graded" not in t):
        raise ServiceError(409, "Сначала закончи текущее задание")
    if task["type"] == "build":
        if not isinstance(answer, list) or sorted(answer) != sorted(task["choices"]):
            raise ServiceError(400, "Используй все слова")
    elif not isinstance(answer, str) or answer not in task["choices"]:
        raise ServiceError(400, "Выбери один из вариантов")
    correct = answer == task["answer"]
    outcome = record_answer(session, user, lesson_key=PRACTICE, step_id=task["step"],
                            result=int(correct), error_type=task["skill"], hinted=hinted and task["type"] == "listen")
    done = tasks[-1] is task
    response = dict(correct=correct, phrase=task["phrase"], explanation=task["explanation"],
                    badge=outcome["badge"], finished=done)
    task["graded"] = response
    if done:
        data["finished"] = True
        mark_lesson_seen(session, user, PRACTICE)
    run.payload = json.dumps(data, ensure_ascii=False)
    session.commit()
    return response
