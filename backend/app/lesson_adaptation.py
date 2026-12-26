"""Small, read-only adjustments to practice from completed, server-graded checks."""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content import get_node
from app.models import StudyCheck, User

PREFIX = "Повторение · "


def history(session: Session, user: User, node_id: str) -> list:
    # One row per node. A retry or reopening the current lesson cannot seed its own practice.
    rows = session.execute(select(StudyCheck.node_id, StudyCheck.questions).where(
        StudyCheck.user_id == user.id, StudyCheck.node_id != node_id,
        StudyCheck.node_id.startswith(user.language + "-"), StudyCheck.completed_at.is_not(None),
    ).order_by(StudyCheck.completed_at.desc(), StudyCheck.id.desc()).limit(12))
    return [(node, json.loads(raw)) for key, raw in rows if (node := get_node(key))]


def _identity(prompt: str) -> str:
    return prompt.removeprefix(PREFIX).casefold().strip().rstrip(".!?。！？")


def review_order(records: list) -> list:
    """Most recent evidence wins. Retire a miss after an independent clean recall."""
    seen, missed, clean = set(), [], []
    for node, questions in records:
        if node["kind"] != "lesson":
            continue
        for q in questions:
            key = _identity(q["prompt"])
            if key in seen:
                continue
            seen.add(key)
            if q.get("_needs_review"):
                missed.append({**q, "_review": False, "prompt": q["prompt"].removeprefix(PREFIX)})
            elif not q.get("_review"):
                clean.append(q)
    return missed + clean


def _reverse(source, others, limit):
    """Ask for the expression from its meaning. Only use previously studied pairs."""
    word, meaning = source["card"]
    choices = [word]
    if "_wrong" in source:
        confused = _identity(source["options"][source["_wrong"]])
        others = sorted(others, key=lambda q: not q.get("card") or _identity(q["card"][1]) != confused)
    for q in others:
        if not q.get("card"):
            continue
        alternate, translation = q["card"]
        if _identity(translation) == _identity(meaning) or any(
                _identity(alternate) == _identity(v) for v in choices):
            continue
        choices.append(alternate)
        if len(choices) >= limit:
            break
    if len(choices) < limit:
        return None
    return dict(type="choice", prompt=f"Как сказать «{meaning}»?", answer=0, options=choices,
                explain=f"{word} — {meaning}")


def adapt(session: Session, user: User, node_id: str, original: list):
    records = history(session, user, node_id)
    # A single yes/no story question is not evidence for a new difficulty level.
    checks = [[q for q in qs if not q.get("_review")] for node, qs in records if node["kind"] == "lesson"]
    checks = [qs for qs in checks if len(qs) >= 2]
    evidence = checks[:2]
    if records and records[0][0]["kind"] == "story" and len(records[0][1]) >= 2:
        evidence = [records[0][1]]
    misses = [sum(bool(q.get("_needs_review")) for q in qs) for qs in evidence]
    support = bool(misses and (misses[0] >= 2 or (len(misses) == 2 and all(misses))))
    steps = list(original)
    if support:
        # Keep every learning objective and its correct answer. Pause timed questions
        # and reduce the first two larger option banks, then return to normal practice.
        reduced = 0
        for i, step in enumerate(steps):
            if step["type"] not in {"speed", "choice", "gap", "listen"}:
                continue
            if step["type"] == "speed":
                step = {**step, "type": "choice", "explain": step.get("explain") or step["options"][step["answer"]]}
                step.pop("seconds", None)
                steps[i] = step
            if reduced < 2 and len(step["options"]) > 2:
                right = step["options"][step["answer"]]
                other = next(option for option in step["options"] if option != right)
                steps[i] = {**step, "options": [right, other], "answer": 0}
                reduced += 1
    ranked = review_order(records)
    pending = [q for q in ranked if q.get("_needs_review")]
    prompts = {_identity(s.get("prompt", "")) for s in steps}
    extra = None
    mode = ""
    if pending:
        for prior in pending:
            if prior.get("card"):
                extra = _reverse(prior, ranked, 2 if support else 3)
            if not extra:
                options, key = prior["options"], prior["key"]
                if support:
                    wrong = prior.get("_wrong", int(not key))
                    options, key = [options[key], options[wrong]], 0
                extra = dict(type="choice", prompt=PREFIX + prior["prompt"], options=options,
                             answer=key, explain=prior["explanation"])
            if _identity(extra["prompt"]) not in prompts:
                mode = "review"
                break
            extra = None
    elif misses == [0, 0] and sum(map(len, checks[:2])) >= 5:
        # Transfer an earlier expression to the reverse direction after two clean lessons.
        pairs = [q for qs in checks for q in qs if q.get("card")]
        for prior in checks[1] + checks[0]:
            if prior.get("card"):
                extra = _reverse(prior, pairs, 4) or _reverse(prior, pairs, 3)
                if extra and _identity(extra["prompt"]) not in prompts:
                    mode = "stretch"
                    break
                extra = None
    if extra:
        # A dialogue cue and the immediate follow-up (listening, speaking
        # or completing a phrase) belong together. Review at a later break.
        at = next((i for i in range(1, len(steps)) if steps[i-1]["type"] not in {"choice", "talk"}
                   and steps[i]["type"] != "choice"), len(steps))
        steps.insert(at, extra)
    if support and steps != original:
        mode = "support"
    if not mode:
        return steps, None
    notes = {
        "support": "Сегодня начнём с более простого выбора, без таймера.",
        "review": "Вернёмся к одной трудной фразе из прошлых занятий.",
        "stretch": "Две проверки без ошибок. Попробуй перевод в обратную сторону.",
    }
    return steps, dict(mode=mode, note=notes[mode])
