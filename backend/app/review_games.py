"""Review mini-games. Phrases come from finished lessons, never from an LLM."""

import json
import random
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.course_pace import BANDS, Track
from app.leveling import steps_for
from app.locking import locked_row
from app.content import chapters_for, ordered_nodes
from app.models import GameResult, GameRound, Progress, StudyCheck, User
from app.services import ServiceError, _mark_studied, _today

GAMES = (
    {
        "id": "phrase_rush",
        "name": "Собери фразу на скорость",
        "reward": 15,
        "time_limit_s": 60,
        "min_ms": 3000,
    },
    {
        "id": "parrot_mistake",
        "name": "Попугай перепутал",
        "reward": 15,
        "time_limit_s": 45,
        "min_ms": 2000,
    },
    {
        "id": "pairs",
        "name": "Слова на тропе",
        "reward": 20,
        "time_limit_s": 60,
        "min_ms": 4000,
    },
)
_BY_ID = {item["id"]: item for item in GAMES}
_ROUND_MINUTES = 10
_COIN_CAP = 5
_PUNCT = re.compile(r"[^\w\s\u4e00-\u9fff]+", re.UNICODE)


def _norm(value: str) -> str:
    return " ".join(_PUNCT.sub(" ", (value or "").lower()).split())


def _tokens(text: str) -> list[str]:
    parts = [part for part in (text or "").split() if part]
    if len(parts) >= 2:
        return parts
    chars = [char for char in (text or "").strip() if not char.isspace()]
    if len(chars) >= 2 and not parts:
        return chars
    return parts or ([text.strip()] if (text or "").strip() else [])


def _from_steps(steps: list[dict]) -> tuple[list[dict], list[dict]]:
    phrases: list[dict] = []
    pairs: list[dict] = []
    seen_phrase: set[str] = set()
    seen_pair: set[str] = set()

    def add_phrase(text: str, ru: str) -> None:
        clean = " ".join((text or "").split())
        key = _norm(clean)
        if not key or key in seen_phrase:
            return
        tokens = _tokens(clean)
        if not tokens:
            return
        seen_phrase.add(key)
        phrases.append({"text": clean, "ru": (ru or "").strip(), "tokens": tokens})

    def add_pair(word: str, ru: str) -> None:
        left = " ".join((word or "").split())
        right = " ".join((ru or "").split())
        key = _norm(left)
        if not key or not right or key in seen_pair:
            return
        seen_pair.add(key)
        pairs.append({"word": left, "ru": right})

    for step in steps:
        kind = step.get("type")
        if kind == "vocab":
            add_pair(step.get("word") or "", step.get("translation") or "")
            add_phrase(step.get("example") or step.get("word") or "", step.get("example_ru") or step.get("translation") or "")
        elif kind == "speak":
            add_phrase(step.get("phrase") or "", step.get("translation") or "")
            add_pair(step.get("phrase") or "", step.get("translation") or "")
        elif kind == "build":
            add_phrase(" ".join(step.get("answer") or []), step.get("ru") or "")
        elif kind == "listen":
            options = step.get("options") or []
            index = step.get("answer")
            ru = options[index] if isinstance(index, int) and 0 <= index < len(options) else ""
            add_phrase(step.get("tts") or "", ru)
        elif kind == "match":
            for pair in step.get("pairs") or []:
                add_pair(pair.get("left") or "", pair.get("right") or "")
    return phrases, pairs


def review_pool(session: Session, user: User) -> tuple[list[dict], list[dict]]:
    """Finished lessons only. A new student gets the first unit, not the whole course."""
    language = user.language or "en"
    done = set(session.scalars(select(Progress.node_id).where(Progress.user_id == user.id)))
    lessons = [
        node for node in ordered_nodes(language)
        if node.get("kind") == "lesson" and node["id"] in done
    ]
    if not lessons:
        first = chapters_for(language)[0]
        lessons = [node for node in first["nodes"] if node.get("kind") == "lesson"]
    phrases: list[dict] = []
    pairs: list[dict] = []
    studied = {}
    if language == "en" and done:
        rows = session.execute(select(StudyCheck.node_id, StudyCheck.questions).where(
            StudyCheck.user_id == user.id, StudyCheck.completed_at.is_not(None),
            StudyCheck.node_id.in_([node["id"] for node in lessons])))
        for key, items in rows:
            band = json.loads(items)[0].get("_band")
            if band in BANDS:
                studied[key] = Track(band)
    for node in lessons:
        if node["id"] in studied:
            steps = steps_for(node["id"], studied[node["id"]])
        else:
            steps = steps_for(node["id"], user) if node["id"].startswith("en-life-") else node.get("steps") or []
        extra_phrases, extra_pairs = _from_steps(steps)
        phrases.extend(extra_phrases)
        pairs.extend(extra_pairs)
    long = [item for item in phrases if len(item["tokens"]) >= 2] or phrases
    return long, pairs


def _row(session: Session, user: User, game: str) -> GameResult:
    row = session.scalar(
        select(GameResult).where(GameResult.user_id == user.id, GameResult.game == game, GameResult.scene == "")
    )
    if row is None:
        row = GameResult(user_id=user.id, game=game, scene="")
        session.add(row)
        session.flush()
    return row


def _day_counts(row: GameResult, today) -> tuple[int, int]:
    if row.plays_on != today:
        return 0, 0
    return int(row.day_plays or 0), int(row.day_coins or 0)


def list_games(session: Session, user: User, now: datetime | None = None) -> list[dict]:
    today = _today(user, now or datetime.now(timezone.utc))
    cards = []
    for spec in GAMES:
        row = session.scalar(
            select(GameResult).where(GameResult.user_id == user.id, GameResult.game == spec["id"], GameResult.scene == "")
        )
        plays, _coins = _day_counts(row, today) if row else (0, 0)
        cards.append({
            "id": spec["id"],
            "name": spec["name"],
            "reward": spec["reward"],
            "best": int(row.best_score) if row else 0,
            "plays_today": plays,
        })
    return cards


def _shuffle(items: list, rng: random.Random) -> list:
    copy = list(items)
    rng.shuffle(copy)
    return copy


def _build_round(game: str, phrases: list[dict], pairs: list[dict], rng: random.Random) -> tuple[list[dict], list[dict]]:
    if game == "phrase_rush":
        pool = phrases[:12] or phrases
        chosen = _shuffle(pool, rng)[:8] or pool[:1]
        items = []
        key = []
        for index, phrase in enumerate(chosen):
            item_id = f"p{index}"
            items.append({
                "id": item_id,
                "prompt": phrase["ru"],
                "tokens": _shuffle(phrase["tokens"], rng),
            })
            key.append({"id": item_id, "text": _norm(phrase["text"])})
        return items, key
    if game == "parrot_mistake":
        vocab = []
        for pair in pairs:
            for token in _tokens(pair["word"]):
                if token not in vocab:
                    vocab.append(token)
        built = []
        for phrase in phrases:
            if len(phrase["tokens"]) < 2 or len(vocab) < 2:
                continue
            for index, token in enumerate(phrase["tokens"]):
                bare = _norm(token)
                swap = next((word for word in vocab if _norm(word) and _norm(word) != bare and _norm(word) not in _norm(phrase["text"])), "")
                if not swap:
                    continue
                words = list(phrase["tokens"])
                words[index] = swap
                options = [token, swap]
                for extra in vocab:
                    if _norm(extra) not in {_norm(token), _norm(swap)}:
                        options.append(extra)
                    if len(options) == 3:
                        break
                built.append({
                    "prompt": phrase["ru"],
                    "words": words,
                    "options": _shuffle(options, rng),
                    "index": index,
                    "word": token,
                })
                break
            if len(built) == 6:
                break
        if not built and phrases:
            phrase = phrases[0]
            token = phrase["tokens"][0]
            built.append({
                "prompt": phrase["ru"],
                "words": list(phrase["tokens"]),
                "options": [token],
                "index": 0,
                "word": token,
            })
        items = []
        key = []
        for index, row in enumerate(built):
            item_id = f"m{index}"
            items.append({
                "id": item_id,
                "prompt": row["prompt"],
                "words": row["words"],
                "options": row["options"],
            })
            key.append({"id": item_id, "index": row["index"], "word": _norm(row["word"])})
        return items, key
    chosen = _shuffle(pairs, rng)[:6] or pairs[:6]
    items = []
    key = []
    deck = []
    for index, pair in enumerate(chosen):
        word_id = f"w{index}"
        translation_id = f"t{index}"
        deck.append({"id": word_id, "kind": "word", "text": pair["word"]})
        deck.append({"id": translation_id, "kind": "translation", "text": pair["ru"]})
        key.append({"id": word_id, "match": translation_id})
    items = _shuffle(deck, rng)
    return items, key


def start_round(session: Session, user: User, game: str, now: datetime | None = None) -> dict:
    spec = _BY_ID.get(game)
    if spec is None:
        raise ServiceError(404, "Нет такой игры")
    if not user.language:
        raise ServiceError(400, "Сначала выбери язык")
    phrases, pairs = review_pool(session, user)
    if game == "pairs" and len(pairs) < 2:
        raise ServiceError(400, "Пока слишком мало выученных слов")
    if game != "pairs" and not phrases:
        raise ServiceError(400, "Пока слишком мало выученных фраз")
    now_n = naive_utc(now)
    rng = random.Random(f"{user.id}:{game}:{now_n.timestamp()}")
    items, key = _build_round(game, phrases, pairs, rng)
    if not items:
        raise ServiceError(400, "Пока слишком мало выученных слов")
    round_id = secrets.token_hex(8)
    session.add(GameRound(
        id=round_id,
        user_id=user.id,
        game=game,
        answer_key=json.dumps(key, ensure_ascii=False),
        created_at=now_n,
    ))
    session.commit()
    return {"round_id": round_id, "items": items, "time_limit_s": spec["time_limit_s"]}


def _phrase_hit(given, expected: str) -> bool:
    if isinstance(given, list):
        text = " ".join(str(part) for part in given)
    else:
        text = str(given or "")
    return _norm(text) == expected


def _parrot_hit(given, expected: dict) -> bool:
    if not isinstance(given, dict):
        return False
    try:
        index = int(given.get("index"))
    except (TypeError, ValueError):
        return False
    return index == int(expected["index"]) and _norm(str(given.get("word") or "")) == expected["word"]


def score_answers(game: str, key: list[dict], answers: dict) -> tuple[int, int]:
    total = len(key)
    correct = 0
    if game == "phrase_rush":
        correct = sum(1 for row in key if _phrase_hit((answers or {}).get(row["id"]), row["text"]))
    elif game == "parrot_mistake":
        correct = sum(1 for row in key if _parrot_hit((answers or {}).get(row["id"]), row))
    else:
        correct = sum(1 for row in key if str((answers or {}).get(row["id"]) or "") == row["match"])
    return correct, total


def finish_round(
    session: Session,
    user: User,
    game: str,
    round_id: str,
    answers: dict | None,
    elapsed_ms: int,
    now: datetime | None = None,
) -> dict:
    spec = _BY_ID.get(game)
    if spec is None:
        raise ServiceError(404, "Нет такой игры")
    user = locked_row(session, User, User.id == user.id)
    row = locked_row(session, GameRound, GameRound.id == round_id)
    if row is None or row.user_id != user.id or row.game != game:
        raise ServiceError(404, "Раунд не найден")
    moment = now or datetime.now(timezone.utc)
    now_n = naive_utc(moment)
    if row.finished_at is not None:
        raise ServiceError(409, "Раунд уже закрыт")
    if now_n - row.created_at > timedelta(minutes=_ROUND_MINUTES):
        row.finished_at = now_n
        session.commit()
        raise ServiceError(400, "Раунд истёк")
    try:
        elapsed = int(elapsed_ms)
    except (TypeError, ValueError):
        raise ServiceError(400, "Не поняла, сколько длилась игра") from None
    if elapsed < spec["min_ms"]:
        row.finished_at = now_n
        row.score = 0
        session.commit()
        raise ServiceError(400, "Слишком быстро для этой игры")
    try:
        key = json.loads(row.answer_key or "[]")
    except json.JSONDecodeError:
        key = []
    correct, total = score_answers(game, key, answers or {})
    score = int(round(100 * correct / total)) if total else 0
    stats = _row(session, user, game)
    today = _today(user, moment)
    if stats.plays_on != today:
        stats.plays_on = today
        stats.day_plays = 0
        stats.day_coins = 0
    stats.day_plays = int(stats.day_plays or 0) + 1
    passed = total > 0 and correct * 2 >= total
    coins = spec["reward"] if passed and int(stats.day_coins or 0) < _COIN_CAP else 0
    if coins:
        stats.day_coins = int(stats.day_coins or 0) + 1
        user.coins = (user.coins or 0) + coins
    previous = int(stats.best_score or 0)
    new_best = score > previous
    if new_best:
        stats.best_score = score
    stats.played = int(stats.played or 0) + 1
    stats.updated_at = now_n
    row.score = score
    row.finished_at = now_n
    _mark_studied(user, now_n, today)
    session.commit()
    return {
        "score": score,
        "correct": correct,
        "total": total,
        "coins_earned": coins,
        "streak": user.streak or 0,
        "best": int(stats.best_score or 0),
        "new_best": new_best,
    }


def leaderboard(session: Session, user: User, now: datetime | None = None) -> dict:
    """Weekly sum of review scores. Friends are the referral graph only."""
    now_n = naive_utc(now)
    since = now_n - timedelta(days=7)
    ids = {user.id}
    if user.referred_by_id:
        ids.add(user.referred_by_id)
    ids.update(session.scalars(select(User.id).where(User.referred_by_id == user.id)))
    people = session.scalars(select(User).where(User.id.in_(ids))).all()
    totals = dict(session.execute(
        select(GameRound.user_id, func.coalesce(func.sum(GameRound.score), 0))
        .where(GameRound.finished_at.is_not(None), GameRound.finished_at >= since, GameRound.user_id.in_(ids))
        .group_by(GameRound.user_id)
    ).all())
    board = [
        {
            "name": "Вы" if person.id == user.id else "Участник",
            "score": int(totals.get(person.id) or 0),
            "you": person.id == user.id,
        }
        for person in people if person.id == user.id or not (person.private_profile or person.kids_mode or person.age_band in {"under14", "teen"})
    ]
    board.sort(key=lambda item: item["score"], reverse=True)
    solo = len(ids) == 1
    return {
        "scope": "self" if solo else "friends",
        "board": board,
    }
