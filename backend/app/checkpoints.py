"""Small comprehension checks. Only the server keeps answer indices."""
import json
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.content import get_node, is_playable, ordered_nodes
from app.leveling import steps_for, story_lines
from app.locking import locked_row
from app.models import Progress, StudyCheck, User
from app.review_games import _from_steps
from app.words import save_word
from app.services import ServiceError, _city_locked, _done, complete_lesson, complete_story

RNG = secrets.SystemRandom()
GOALS = {
    "conversation": "Проверь, как продолжить разговор и уточнить детали.",
    "choice": "Выбери выражение, которое подходит по смыслу.",
    "vocabulary": "Вспомни значение слов без подсказки.",
    "speak": "Проверь, понимаешь ли ты произнесённые фразы.",
    "listen": "Вспомни смысл услышанных фраз.",
    "match": "Соедини выражение с его значением.",
    "build": "Проверь смысл собранных предложений.",
}


def _question(prompt, answer, distractors, explanation):
    others = list(dict.fromkeys(x for x in distractors if x and x.casefold() != answer.casefold()))
    if not others:
        return None
    options = [answer, *RNG.sample(others, min(3, len(others)))]
    RNG.shuffle(options)
    return dict(prompt=prompt, options=options, key=options.index(answer), explanation=explanation)


def _terms(node):
    phrases, pairs = _from_steps(node.get("steps", []))
    return [(v["word"], v["ru"]) for v in pairs] or [
        (v["text"], v["ru"]) for v in phrases if v["ru"]
    ]


def questions_for(node, user, review=None):
    nodes = ordered_nodes(node["language"])
    if node["kind"] == "story":
        lines = story_lines(node["id"], user) or node["lines"]
        spoken = [line["text"] for line in lines if line["speaker"] == "npc"]
        if not spoken:
            spoken = [lines[0]["text"]]
        others = [line["text"] for n in nodes if n["kind"] == "story"
                  for line in n["lines"] if line["speaker"] == "npc" and line["text"] not in spoken]
        return [_question("Какая реплика прозвучала в сцене?", spoken[0], others,
                          "В сцене прозвучало «" + spoken[0] + "».")]
    questions = []
    node = {**node, "steps": steps_for(node["id"], user)}
    for step in node["steps"]:
        if step["type"] in {"choice", "speed", "gap"} and step.get("options"):
            answer = step["options"][step["answer"]]
            questions.append(_question(step["prompt"], answer, step["options"],
                                       step.get("explain") or answer))
    terms = _terms(node)
    if node.get("skill") == "conversation":
        terms = [(s["phrase"], s["translation"]) for s in node["steps"] if s["type"] == "speak"]
    pool = [ru for _, ru in terms]
    if len(set(pool)) < 4:
        pool.extend(ru for n in nodes if n["kind"] == "lesson" for _, ru in _terms(n))
    for word, ru in terms:
        question = _question(f"Что значит «{word}»?", ru, pool, f"{word} — {ru}")
        if question:
            questions.append({**question, "card": [word, ru]})
    unique = {q["prompt"]: q for q in questions if q}
    # Prefer a change of task after the last practice question. Short lessons
    # keep the original question pool when removing it would shorten the check.
    if len(unique) > 3 and node["steps"]:
        unique.pop(node["steps"][-1].get("prompt"), None)
    batch = RNG.sample(list(unique.values()), min(len(unique), 3))
    if review:
        old = [q for q in questions_for(review, user) if q["prompt"] not in unique]
        if old:
            batch.append({**old[0], "prompt": "Повторение · " + old[0]["prompt"]})
    return batch


def begin(session: Session, user: User, node_id: str):
    user = locked_row(session, User, User.id == user.id)
    node = get_node(node_id)
    if not user.onboarded or not node or node["language"] != user.language:
        raise ServiceError(404, "Занятие не найдено")
    if _city_locked(user, node) or not is_playable(node_id, _done(session, user.id)):
        raise ServiceError(403, "Занятие пока закрыто")
    row = session.scalar(select(StudyCheck).filter_by(user_id=user.id, node_id=node_id))
    now = naive_utc()
    if not row or row.completed_at or now - row.started_at > timedelta(hours=2):
        prior = session.scalars(select(Progress.node_id).where(
            Progress.user_id == user.id, Progress.node_id != node_id,
            Progress.node_id.startswith(user.language + "-"),
        ).order_by(Progress.mistakes.desc(), Progress.completed_at.desc()).limit(12))
        review = next((n for key in prior if (n := get_node(key)) and n["kind"] == "lesson"), None)
        questions = questions_for(node, user, review)
        if not questions or not all(questions):
            raise ServiceError(409, "Не удалось собрать проверку")
        if not row:
            row = StudyCheck(user_id=user.id, node_id=node_id)
            session.add(row)
        row.questions = json.dumps(questions, ensure_ascii=False)
        row.token = secrets.token_hex(16)
        row.started_at = now
        row.completed_at = None
        row.mistakes = 0
    public = [{"prompt": q["prompt"], "options": q["options"]} for q in json.loads(row.questions)]
    session.commit()
    return {"token": row.token, "questions": public,
            "goal": GOALS.get(node.get("skill"), "Вспомни реплику собеседника.")}


def submit(session: Session, user: User, node_id: str, kind: str, token: str, answers: list[int]):
    user = locked_row(session, User, User.id == user.id)
    row = session.scalar(select(StudyCheck).filter_by(user_id=user.id, node_id=node_id, token=token))
    node = get_node(node_id)
    if not row or not node or node["kind"] != kind or node["language"] != user.language:
        raise ServiceError(409, "Открой проверку ещё раз")
    if not row.completed_at and naive_utc() - row.started_at > timedelta(hours=2):
        raise ServiceError(409, "Время проверки истекло")
    questions = json.loads(row.questions)
    if len(answers) != len(questions) or any(
        not 0 <= a < len(q["options"]) for a, q in zip(answers, questions)
    ):
        raise ServiceError(422, "Ответь на все вопросы")
    errors = [dict(index=i, explanation=q["explanation"]) for i, q in enumerate(questions)
              if answers[i] != q["key"]]
    if errors and not row.completed_at:
        for error in errors:
            q = questions[error["index"]]
            if q.get("card"):
                save_word(session, user, *q["card"], missed=True)
        row.mistakes = min(30, row.mistakes + len(errors))
        session.commit()
        raise ServiceError(422, {"message": "Посмотри разбор и попробуй снова", "errors": errors})
    row.completed_at = row.completed_at or naive_utc()
    # Both completion services commit progress and the check in the same transaction.
    if kind == "story":
        return complete_story(session, user, node_id)
    return complete_lesson(session, user, node_id, row.mistakes, 0 if row.mistakes else len(questions))
