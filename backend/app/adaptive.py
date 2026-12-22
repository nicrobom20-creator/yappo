"""Adaptive CEFR engine: Elo per skill, hysteresis, mixed lesson assembly."""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.content_bank import BANK, BY_ID, CEFR_LEVELS, FORMATS, SKILLS
from app.models import LessonRun, Mistake, SeenItem, SkillRating, User

HYSTERESIS = 30
THRESHOLDS = (("A1", 0), ("A2", 250), ("B1", 450), ("B2", 650), ("C1", 820))
START_SCORE = {
    "start": 120,
    "words": 180,
    "base": 320,
    "talk": 400,
    "confident": 540,
}
CEFR_SCORE = {"A1": 140, "A2": 340, "B1": 540, "B2": 730, "C1": 880}
SKILL_RU = {
    "vocab": "Слова",
    "grammar": "Грамматика",
    "listening": "На слух",
    "speaking": "Разговор",
}
INTERVALS = (1, 3, 7, 14)
FAST_MS = 8000
LESSON_SIZE = 9


def clamp(value: float, low: float = 0, high: float = 1000) -> int:
    return int(max(low, min(high, round(value))))


def expected_score(skill: float, difficulty: float) -> float:
    return 1.0 / (1.0 + math.pow(10.0, (difficulty - skill) / 400.0))


def k_factor(answers: int) -> int:
    return 48 if int(answers or 0) < 50 else 32


def elo_update(score: float, difficulty: float, result: float, answers: int) -> int:
    result = max(0.0, min(1.0, float(result)))
    nxt = float(score) + k_factor(answers) * (result - expected_score(score, difficulty))
    return clamp(nxt)


def raw_cefr(score: float) -> str:
    value = float(score)
    if value < 250:
        return "A1"
    if value < 450:
        return "A2"
    if value < 650:
        return "B1"
    if value < 820:
        return "B2"
    return "C1"


def apply_hysteresis(score: float, current: str | None) -> str:
    raw = raw_cefr(score)
    if not current or current not in CEFR_LEVELS:
        return raw
    if CEFR_LEVELS.index(raw) > CEFR_LEVELS.index(current):
        return raw
    if CEFR_LEVELS.index(raw) < CEFR_LEVELS.index(current):
        floor = dict(THRESHOLDS)[current]
        if float(score) < floor - HYSTERESIS:
            return raw
        return current
    return current


def overall_rating(scores: dict[str, float]) -> float:
    weights = {"vocab": 1.0, "grammar": 1.0, "listening": 1.0, "speaking": 1.2}
    total_w = 0.0
    total = 0.0
    for skill, weight in weights.items():
        total += float(scores.get(skill, 0)) * weight
        total_w += weight
    return total / total_w if total_w else 0.0


def start_score_for(user: User) -> int:
    raw = (user.placement_level or user.english_level or "start").strip()
    return START_SCORE.get(raw, 140)


def ensure_ratings(session: Session, user: User) -> dict[str, SkillRating]:
    rows = {
        row.skill: row
        for row in session.scalars(select(SkillRating).where(SkillRating.user_id == user.id))
    }
    seed = start_score_for(user)
    now = naive_utc()
    for skill in SKILLS:
        if skill not in rows:
            row = SkillRating(user_id=user.id, skill=skill, score=seed, updated_at=now)
            session.add(row)
            rows[skill] = row
    session.flush()
    scores = {skill: rows[skill].score for skill in SKILLS}
    computed = apply_hysteresis(overall_rating(scores), user.cefr or None)
    if not user.cefr:
        user.cefr = computed
    return rows


def effective_cefr(user: User, scores: dict[str, float] | None = None) -> str:
    locked = (user.level_override or "").strip().upper()
    if locked in CEFR_LEVELS:
        return locked
    if user.cefr in CEFR_LEVELS:
        return user.cefr
    if scores:
        return raw_cefr(overall_rating(scores))
    return "A1"


def rating_payload(session: Session, user: User) -> dict:
    rows = ensure_ratings(session, user)
    scores = {skill: int(rows[skill].score) for skill in SKILLS}
    overall = overall_rating(scores)
    cefr = effective_cefr(user, scores)
    return {
        "cefr": cefr,
        "computed": apply_hysteresis(overall, user.cefr or None),
        "overall": int(round(overall)),
        "level_override": user.level_override or "",
        "skills": [
            {"id": skill, "label": SKILL_RU[skill], "score": scores[skill]}
            for skill in SKILLS
        ],
        "answers": int(user.adaptive_answers or 0),
    }


def _blocked_ids(session: Session, user: User, lesson_key: str) -> set[str]:
    blocked: set[str] = set()
    last_key = user.last_lesson_key or ""
    if last_key and last_key != lesson_key:
        blocked.update(
            session.scalars(
                select(SeenItem.item_id).where(
                    SeenItem.user_id == user.id, SeenItem.lesson_key == last_key
                )
            )
        )
    recent = session.scalars(
        select(SeenItem.item_id)
        .where(SeenItem.user_id == user.id)
        .order_by(SeenItem.seen_at.desc())
        .limit(12)
    )
    blocked.update(recent)
    return blocked


def _due_mistakes(session: Session, user: User) -> list[Mistake]:
    now = naive_utc()
    rows = session.scalars(
        select(Mistake)
        .where(Mistake.user_id == user.id, Mistake.misses > 0)
        .order_by(Mistake.due_at.asc().nullsfirst(), Mistake.misses.desc())
    ).all()
    due = []
    for row in rows:
        if row.due_at is None or row.due_at <= now:
            due.append(row)
    return due


def _pick(pool: list[dict], used: set[str], blocked: set[str], rng: random.Random) -> dict | None:
    fresh = [item for item in pool if item["id"] not in used and item["id"] not in blocked]
    if not fresh:
        fresh = [item for item in pool if item["id"] not in used]
    if not fresh:
        return None
    return rng.choice(fresh)


def _level_pool(cefr: str, stretch: bool = False) -> list[dict]:
    if stretch:
        index = min(len(CEFR_LEVELS) - 1, CEFR_LEVELS.index(cefr) + 1)
        target = CEFR_LEVELS[index]
        pool = [item for item in BANK if item["cefr"] == target]
        if pool:
            return pool
    return [item for item in BANK if item["cefr"] == cefr] or list(BANK)


def _distractors(item: dict, harder: bool) -> list[str]:
    same = [other["en"] for other in BANK if other["id"] != item["id"] and other["cefr"] == item["cefr"]]
    near = [other["en"] for other in BANK if other["id"] != item["id"] and other["topic"] == item["topic"]]
    source = near if harder and near else same
    random.shuffle(source)
    out = []
    for text in source:
        if text != item["en"] and text not in out:
            out.append(text)
        if len(out) >= (3 if harder else 2):
            break
    while len(out) < 2:
        out.append("Not this one")
    return out


def _fix_payload(item: dict) -> dict:
    wrong = item.get("wrong") or ""
    correct = item["en"]
    if not wrong or wrong.strip().lower() == correct.strip().lower():
        words = correct.replace(".", "").split()
        if len(words) >= 2:
            swapped = words[:]
            swapped[0], swapped[1] = swapped[1], swapped[0]
            wrong = " ".join(swapped)
        else:
            wrong = correct + " now"
    tokens = wrong.replace(".", "").replace("?", "").split()
    target = ""
    correct_words = set(correct.replace(".", "").replace("?", "").replace(",", "").lower().split())
    for token in tokens:
        if token.lower().strip(",.?") not in correct_words:
            target = token
            break
    if not target and tokens:
        target = tokens[0]
    options = [correct.split()[0] if correct.split() else "is"]
    # Prefer a small set of grammar forms when the mistake is don't/doesn't.
    if "don't" in wrong.lower() or "doesn't" in wrong.lower():
        options = ["doesn't", "isn't", "not", "didn't"]
        answer = "doesn't" if "doesn't" in correct.lower() else "don't"
    else:
        correct_words = correct.replace(".", "").replace("?", "").split()
        wrong_words = wrong.replace(".", "").replace("?", "").split()
        answer = target or (correct_words[0] if correct_words else "is")
        for word in correct_words:
            if word.lower() not in {item.lower() for item in wrong_words}:
                answer = word
                break
        extras = [target, "doesn't", "don't", "is", "are"]
        options = [answer]
        for extra in extras:
            clean = (extra or "").strip("?.!,")
            if clean and clean not in options:
                options.append(clean)
            if len(options) >= 4:
                break
    return {
        "sentence": wrong,
        "tokens": tokens,
        "wrong_word": target,
        "options": options,
        "fix": answer,
        "correct": correct,
    }


def _practice_level(fmt, scores, cefr):
    # A weaker listening score need not make vocabulary tasks easier.
    skill = {"listen":"listening", "dialogue":"speaking", "fix":"grammar", "cloze":"grammar",
             "build":"grammar", "blitz":"vocab"}.get(fmt)
    if not skill:
        return cefr
    measured = apply_hysteresis(scores[skill], cefr)
    base = CEFR_LEVELS.index(cefr)
    rank = max(base-1, min(base+1, CEFR_LEVELS.index(measured)))
    return CEFR_LEVELS[rank]


def build_step(item: dict, fmt: str, *, harder: bool, hide_ru: bool, index: int) -> dict:
    skill = item["skill"]
    if fmt == "listen":
        skill = "listening"
    elif fmt == "dialogue":
        skill = "speaking"
    elif fmt in {"fix", "build", "cloze"}:
        skill = "grammar"
    elif fmt == "blitz":
        skill = "vocab"
    step = {
        "id": f"{item['id']}:{fmt}:{index}",
        "item_id": item["id"],
        "type": fmt,
        "format": fmt,
        "skill": skill,
        "cefr": item["cefr"],
        "difficulty": int(item["difficulty"]) + (80 if harder else 0),
        "topic": item["topic"],
        "explain": item["explain"],
        "phrase": item["en"],
        "tts": item["en"],
        "hide_ru": hide_ru,
        "harder": harder,
    }
    if fmt == "build":
        extra = []
        if harder or item["cefr"] in {"B1", "B2", "C1"}:
            extra = [word for word in ("really", "just", "the", "please") if word not in item["parts"]][:2]
        step.update({
            "prompt": "Собери фразу",
            "sub": "Переведи на английский",
            "ru": item["ru"],
            "answer": list(item["parts"]),
            "extra": extra,
        })
    elif fmt == "listen":
        options = [item["en"], *_distractors(item, harder)]
        random.shuffle(options)
        step.update({
            "prompt": "Послушай и найди ошибку" if harder else "Что ты слышишь?",
            "sub": "На B1 субтитров нет — только на слух." if hide_ru else (item["ru"] if not hide_ru else ""),
            "options": options,
            "answer": options.index(item["en"]),
            "translation": "" if hide_ru else item["ru"],
        })
    elif fmt == "fix":
        payload = _fix_payload(item)
        step.update({
            "prompt": "Послушай и найди ошибку",
            "sub": "Выбери правильную форму.",
            "sentence": payload["sentence"],
            "tokens": payload["tokens"],
            "wrong_word": payload["wrong_word"],
            "options": payload["options"],
            "answer": payload["options"].index(payload["fix"]) if payload["fix"] in payload["options"] else 0,
            "fix": payload["fix"],
            "correct": payload["correct"],
            "translation": "" if hide_ru else item["ru"],
        })
    elif fmt == "dialogue":
        same_topic = [other["en"] for other in BANK if other["id"] != item["id"] and other["topic"] == item["topic"] and other["cefr"] == item["cefr"]]
        random.shuffle(same_topic)
        others = same_topic[:2] or _distractors(item, True)
        beats = [{"text": item["en"], "note": item["explain"], "best": True}]
        for text in others[:2]:
            beats.append({"text": text, "note": "Смысл не тот, и разговор сбивается.", "best": False})
        random.shuffle(beats)
        situations = {
            "cafe": "Бариста ждёт заказ.",
            "airport": "На контроле ждут короткую фразу.",
            "work": "Коллега ждёт живой ответ.",
            "dating": "Собеседник ждёт естественную реплику.",
            "travel": "Тебя спрашивают в городе.",
            "tech": "На созвоне нужна короткая фраза.",
            "emergency": "Нужна ясная просьба о помощи.",
            "slang": "Ответь по-живому, не учебником.",
            "smalltalk": "Короткий small talk.",
        }
        step.update({
            "prompt": situations.get(item["topic"], "Скажи живой ответ."),
            "situation": situations.get(item["topic"], ""),
            "beats": beats,
            "translation": "" if hide_ru else item["ru"],
            "accept": [item["en"]],
        })
    elif fmt == "cloze":
        options = [item["gap_answer"], *_distractors(item, harder)]
        # Cloze options should be short words when possible.
        word_opts = [item["gap_answer"]]
        pool = [other for other in BANK if other["id"] != item["id"] and other["cefr"] == item["cefr"]]
        random.shuffle(pool)
        for other in pool:
            bit = (other["gap_answer"] or other["en"].split()[-1]).strip("?.!,")
            if bit and bit.lower() != item["gap_answer"].lower() and bit not in word_opts:
                word_opts.append(bit)
            if len(word_opts) >= 4:
                break
        while len(word_opts) < 3:
            word_opts.append("please" if "please" not in word_opts else "now")
        random.shuffle(word_opts)
        story = f"Яппо пишет в чат: «{item['gap']}»"
        step.update({
            "prompt": "Контекст",
            "sub": "Вставь пропущенное слово",
            "story": story,
            "gap": item["gap"],
            "options": word_opts,
            "answer": word_opts.index(item["gap_answer"]) if item["gap_answer"] in word_opts else 0,
            "translation": "" if hide_ru else item["ru"],
        })
    elif fmt == "blitz":
        mates = [item]
        pool = [other for other in BANK if other["id"] != item["id"] and other["cefr"] == item["cefr"]]
        random.shuffle(pool)
        for other in pool:
            mates.append(other)
            if len(mates) >= 4:
                break
        step.update({
            "prompt": "Блиц-пары",
            "sub": "Собери пары на время. Комбо даёт множитель.",
            "pairs": [{"left": row["en"], "right": row["ru"], "item_id": row["id"]} for row in mates],
            "seconds": 18 if harder else 22,
            "combo": True,
        })
    else:
        step["type"] = "build"
    return step


def _formats_for(count: int, rng: random.Random) -> list[str]:
    order = list(FORMATS)
    rng.shuffle(order)
    out: list[str] = []
    cursor = 0
    while len(out) < count:
        fmt = order[cursor % len(order)]
        if out and fmt == out[-1]:
            fmt = order[(cursor + 1) % len(order)]
        out.append(fmt)
        cursor += 1
        if cursor % len(order) == 0:
            rng.shuffle(order)
            if out and order[0] == out[-1]:
                order.append(order.pop(0))
    return out


def assemble_lesson(
    session: Session,
    user: User,
    lesson_key: str,
    *,
    topic: str | None = None,
    rng: random.Random | None = None,
) -> dict:
    rng = rng or random.Random()
    rows = ensure_ratings(session, user)
    scores = {skill: rows[skill].score for skill in SKILLS}
    cefr = effective_cefr(user, scores)
    blocked = _blocked_ids(session, user, lesson_key)
    used: set[str] = set()
    chosen: list[tuple[dict, str]] = []

    n_review = max(1, round(LESSON_SIZE * 0.15))
    n_stretch = max(1, round(LESSON_SIZE * 0.25))
    n_core = LESSON_SIZE - n_review - n_stretch

    due = _due_mistakes(session, user)
    for mistake in due:
        match = next((item for item in BANK if item["en"].lower() == (mistake.phrase or "").lower()), None)
        if match and match["id"] not in used and match["id"] not in blocked:
            chosen.append((match, "review"))
            used.add(match["id"])
        if len([kind for _, kind in chosen if kind == "review"]) >= n_review:
            break

    core_pool = _level_pool(cefr)
    if topic:
        topical = [item for item in core_pool if item["topic"] == topic]
        if topical:
            core_pool = topical + core_pool
    stretch_pool = _level_pool(cefr, stretch=True)

    while len([kind for _, kind in chosen if kind == "core"]) < n_core:
        item = _pick(core_pool, used, blocked, rng)
        if item is None:
            break
        chosen.append((item, "core"))
        used.add(item["id"])
    while len([kind for _, kind in chosen if kind == "stretch"]) < n_stretch:
        item = _pick(stretch_pool, used, blocked, rng)
        if item is None:
            break
        chosen.append((item, "stretch"))
        used.add(item["id"])
    while len(chosen) < LESSON_SIZE:
        nearby = _level_pool(cefr) + _level_pool(cefr, stretch=True)
        item = _pick(nearby, used, blocked, rng)
        if item is None:
            break
        chosen.append((item, "core"))
        used.add(item["id"])

    rng.shuffle(chosen)
    formats = _formats_for(len(chosen), rng)
    hide_ru = CEFR_LEVELS.index(cefr) >= CEFR_LEVELS.index("B1")
    steps = []
    for index, ((item, bucket), fmt) in enumerate(zip(chosen, formats)):
        harder = bucket == "stretch"
        if not user.level_override and user.adaptive_answers >= 6 and bucket != "review":
            local = _practice_level(fmt, scores, cefr)
            if local != cefr:
                # A remedial item never doubles as a stretch question.
                pool = [row for row in _level_pool(local) if row["id"] not in blocked | used]
                if pool:
                    item = rng.choice(pool)
                    used.add(item["id"])
                    harder = False
        subtitles_off = CEFR_LEVELS.index(item["cefr"]) >= CEFR_LEVELS.index("B1")
        steps.append(build_step(item, fmt, harder=harder,
                                hide_ru=subtitles_off and fmt in {"listen", "fix", "dialogue"}, index=index))

    # Guarantee no two identical formats in a row.
    for i in range(1, len(steps)):
        if steps[i]["format"] == steps[i - 1]["format"]:
            for j in range(i + 1, len(steps)):
                if steps[j]["format"] != steps[i - 1]["format"] and (j + 1 == len(steps) or steps[j + 1]["format"] != steps[i]["format"]):
                    steps[i], steps[j] = steps[j], steps[i]
                    break

    payload = {
        "id": lesson_key,
        "cefr": cefr,
        "hide_ru": hide_ru,
        "badge": f"Уровень {cefr}",
        "steps": steps,
        "mix": {"core": n_core, "stretch": n_stretch, "review": n_review},
    }
    run = session.scalar(select(LessonRun).where(LessonRun.user_id == user.id, LessonRun.lesson_key == lesson_key))
    if run and run.payload and (user.last_lesson_key or "") != lesson_key:
        try:
            stored = json.loads(run.payload)
        except json.JSONDecodeError:
            stored = None
        if stored and stored.get("steps"):
            return stored
    blob = json.dumps(payload, ensure_ascii=False)
    now = naive_utc()
    if run is None:
        session.add(LessonRun(
            user_id=user.id,
            lesson_key=lesson_key,
            payload=blob,
            clean_streak=0,
            error_skill="",
            error_count=0,
            difficulty_shift=0,
            created_at=now,
            updated_at=now,
        ))
    else:
        run.payload = blob
        run.clean_streak = 0
        run.error_skill = ""
        run.error_count = 0
        run.difficulty_shift = 0
        run.updated_at = now
    session.flush()
    return payload


def _mark_seen(session: Session, user: User, lesson_key: str, item_ids: list[str]) -> None:
    now = naive_utc()
    # Reuse a single query for the entire lesson, including replays.
    rows = {r.item_id:r for r in session.scalars(select(SeenItem).where(
        SeenItem.user_id == user.id, SeenItem.lesson_key == lesson_key, SeenItem.item_id.in_(item_ids)))}
    for item_id in dict.fromkeys(item_ids):
        if item_id in rows:
            rows[item_id].seen_at = now
        else:
            session.add(SeenItem(user_id=user.id, item_id=item_id, lesson_key=lesson_key, seen_at=now))
    user.last_lesson_key = lesson_key


def schedule_mistake(session: Session, user: User, phrase: str, translation: str, error_type: str) -> None:
    text = " ".join((phrase or "").split())[:180]
    if len(text) < 2:
        return
    now = naive_utc()
    row = session.scalar(select(Mistake).where(Mistake.user_id == user.id, Mistake.phrase == text))
    if row is None:
        session.add(Mistake(
            user_id=user.id,
            phrase=text,
            translation=(translation or "")[:180],
            misses=1,
            last_at=now,
            error_type=(error_type or "")[:16],
            interval_days=1,
            due_at=now + timedelta(days=1),
        ))
        return
    row.misses = int(row.misses or 0) + 1
    row.last_at = now
    row.error_type = (error_type or row.error_type or "")[:16]
    current = int(row.interval_days or 1)
    nxt = next((step for step in INTERVALS if step > current), INTERVALS[-1])
    if row.misses > 1:
        nxt = 1
    row.interval_days = nxt
    row.due_at = now + timedelta(days=nxt)
    if translation:
        row.translation = translation[:180]


def record_answer(
    session: Session,
    user: User,
    *,
    lesson_key: str,
    step_id: str,
    result: float,
    ms: int = 0,
    error_type: str = "",
    hinted: bool = False,
) -> dict:
    rows = ensure_ratings(session, user)
    run = session.scalar(select(LessonRun).where(LessonRun.user_id == user.id, LessonRun.lesson_key == lesson_key))
    payload = json.loads(run.payload) if run and run.payload else {"steps": []}
    step = next((item for item in payload.get("steps") or [] if item.get("id") == step_id), None)
    skill = (step or {}).get("skill") or "vocab"
    if skill not in SKILLS:
        skill = "vocab"
    difficulty = float((step or {}).get("difficulty") or 400)
    scored = float(result)
    if hinted and scored >= 1:
        scored = 0.5
    if scored >= 1 and ms and ms > FAST_MS:
        scored = 0.5
    before_scores = {name: rows[name].score for name in SKILLS}
    before_cefr = effective_cefr(user, before_scores)
    answers = int(user.adaptive_answers or 0)
    rows[skill].score = elo_update(rows[skill].score, difficulty, scored, answers)
    rows[skill].updated_at = naive_utc()
    user.adaptive_answers = answers + 1
    after_scores = {name: rows[name].score for name in SKILLS}
    computed = apply_hysteresis(overall_rating(after_scores), user.cefr or before_cefr)
    level_up = None
    previous = user.cefr or before_cefr
    if not user.level_override:
        if CEFR_LEVELS.index(computed) > CEFR_LEVELS.index(previous or "A1"):
            level_up = {
                "from": previous or "A1",
                "to": computed,
                "title": f"Яппо поднял твой уровень: {previous or 'A1'} → {computed}",
                "skills": [
                    {
                        "id": name,
                        "label": SKILL_RU[name],
                        "score": after_scores[name],
                        "delta": after_scores[name] - before_scores[name],
                    }
                    for name in SKILLS
                ],
            }
        user.cefr = computed
    elif not user.cefr:
        user.cefr = computed

    adjust = "none"
    explanation = ""
    clean = scored >= 1 and (not ms or ms <= FAST_MS) and not hinted
    if run:
        if clean:
            run.clean_streak = int(run.clean_streak or 0) + 1
            run.error_count = 0
            run.error_skill = ""
        else:
            run.clean_streak = 0
            kind = error_type or skill
            if run.error_skill == kind:
                run.error_count = int(run.error_count or 0) + 1
            else:
                run.error_skill = kind
                run.error_count = 1
        if int(run.clean_streak or 0) >= 3:
            run.difficulty_shift = int(run.difficulty_shift or 0) + 80
            adjust = "up"
            run.clean_streak = 0
        elif int(run.error_count or 0) >= 2:
            run.difficulty_shift = int(run.difficulty_shift or 0) - 100
            adjust = "down"
            explanation = (step or {}).get("explain") or "Коротко: сравни форму с правильным вариантом и повтори позже."
            run.error_count = 0
        run.updated_at = naive_utc()

    if result < 1 and step:
        schedule_mistake(session, user, step.get("phrase") or "", step.get("translation") or "", error_type or skill)

    session.flush()
    badge = f"Уровень {effective_cefr(user, after_scores)}"
    if adjust == "up":
        badge = f"{badge} · сложнее ↑"
    return {
        "ok": True,
        "adjust": adjust,
        "badge": badge,
        "explanation": explanation,
        "level_up": level_up,
        "rating": rating_payload(session, user),
        "result": scored,
    }


def mark_lesson_seen(session: Session, user: User, lesson_key: str) -> None:
    run = session.scalar(select(LessonRun).where(LessonRun.user_id == user.id, LessonRun.lesson_key == lesson_key))
    if run is None:
        return
    payload = json.loads(run.payload or "{}")
    ids = [step.get("item_id") for step in payload.get("steps") or [] if step.get("item_id")]
    _mark_seen(session, user, lesson_key, ids)


def next_lesson_meta(session: Session, user: User) -> dict:
    rating = rating_payload(session, user)
    topic = "airport" if rating["cefr"] in {"B1", "B2", "C1"} else "cafe"
    titles = {
        "cafe": "В кафе",
        "airport": "В аэропорту",
    }
    return {
        "cefr": rating["cefr"],
        "topic": topic,
        "title": titles.get(topic, "Следующий урок"),
        "line": f"Следующий урок: «{titles.get(topic, 'Практика')}»",
        "detail": "Упор на разговор · 6 форматов",
        "rating": rating,
    }
