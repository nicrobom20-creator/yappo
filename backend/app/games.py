"""Mini-games: memory pairs from the current course, scored on the server."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.game_scenes import SCENES, scene_by_id
from app.leveling import resolve_band
from app.models import GameResult, User
from app.phrase_bank import BANK
from app.services import ServiceError, _add_xp, is_premium, serialize_user

_RANK = {"beginner": 0, "mid": 8, "advanced": 16}


def memory_pairs(user: User, count: int = 6) -> list[dict]:
    count = 8 if count == 8 else 6
    language = user.language or "en"
    bank = BANK.get(language) or BANK["en"]
    start = _RANK.get(resolve_band(user), 0) % len(bank)
    picked: list[dict] = []
    seen: set[str] = set()
    index = 0
    while len(picked) < count and index < len(bank) * 2:
        item = bank[(start + index) % len(bank)]
        index += 1
        if item["say"] in seen:
            continue
        seen.add(item["say"])
        picked.append({"front": item["say"], "back": item["ru"]})
    return picked


def _row(session: Session, user: User, game: str, scene: str) -> GameResult:
    row = session.scalar(
        select(GameResult).where(
            GameResult.user_id == user.id,
            GameResult.game == game,
            GameResult.scene == scene,
        )
    )
    if row is None:
        row = GameResult(user_id=user.id, game=game, scene=scene)
        session.add(row)
        session.flush()
    return row


def _today(user: User, now: datetime):
    from app.services import _today as local_today

    return local_today(user, now)


def _grant(session: Session, user: User, row: GameResult, score: int, now: datetime) -> int:
    today = _today(user, now)
    first_today = row.last_xp_on != today
    improved = row.played == 0 or score > row.best_score
    grant = max(6, score // 4) if improved or first_today else 0
    if grant:
        _add_xp(session, user, grant, "game", now)
        row.xp_total = (row.xp_total or 0) + grant
        row.last_xp_on = today
    if row.played == 0 or score > row.best_score:
        row.best_score = score
    row.played = (row.played or 0) + 1
    row.updated_at = now
    return grant


def finish_memory(session: Session, user: User, moves: int, seconds: int, pairs: int) -> dict:
    if pairs not in {6, 8}:
        raise ServiceError(400, "Нужно 6 или 8 пар")
    if not pairs <= moves <= 80:
        raise ServiceError(400, "Странное число ходов")
    if not 0 <= seconds <= 900:
        raise ServiceError(400, "Странное время")
    extra = moves - pairs
    score = max(1, pairs * 20 - extra * 3 - min(seconds, 300) // 8)
    now = naive_utc()
    row = _row(session, user, "memory", "")
    previous = row.best_moves or 0
    grant = _grant(session, user, row, score, now)
    if row.best_moves == 0 or moves < row.best_moves or previous == 0:
        row.best_moves = moves
        row.best_seconds = seconds
    elif score >= row.best_score and seconds < (row.best_seconds or 10**9):
        row.best_seconds = seconds
    session.commit()
    return {
        "score": score,
        "xp": grant,
        "best_score": row.best_score,
        "best_moves": row.best_moves,
        "best_seconds": row.best_seconds,
        "user": serialize_user(session, user),
    }


def _study_band(user: User) -> str:
    band = resolve_band(user)
    return "advanced" if band in {"mid", "advanced"} else "beginner"


def scene_script(user: User, scene_id: str) -> dict:
    scene = scene_by_id(scene_id)
    if scene is None:
        raise ServiceError(404, "Нет такой сцены")
    locked = not scene["free"] and not is_premium(user)
    if locked:
        raise ServiceError(403, "Эта сцена открывается с Premium")
    language = user.language if user.language in scene["lines"] else "en"
    band = _study_band(user)
    beats = scene["lines"][language].get(band) or scene["lines"][language]["beginner"]
    return {
        "id": scene["id"],
        "title": scene["title"],
        "blurb": scene["blurb"],
        "language": language,
        "beats": [
            {
                "npc": beat["npc"],
                "choices": [beat["good"], *beat["bad"]],
                "ok": beat["ok"],
                "nudge": beat["nudge"],
            }
            for beat in beats
        ],
    }


def finish_dialogue(session: Session, user: User, scene_id: str, picks: list[str]) -> dict:
    scene = scene_by_id(scene_id)
    if scene is None:
        raise ServiceError(404, "Нет такой сцены")
    if not scene["free"] and not is_premium(user):
        raise ServiceError(403, "Эта сцена открывается с Premium")
    language = user.language if user.language in scene["lines"] else "en"
    band = _study_band(user)
    beats = scene["lines"][language].get(band) or scene["lines"][language]["beginner"]
    if len(picks) != len(beats):
        raise ServiceError(400, "Нужен ответ на каждую реплику")
    score = sum(1 for pick, beat in zip(picks, beats) if str(pick).strip() == beat["good"])
    now = naive_utc()
    row = _row(session, user, "dialogue", scene_id)
    grant = _grant(session, user, row, score * 20, now)
    session.commit()
    if score == len(beats):
        ending = "Разговор сложился."
    elif score >= 2:
        ending = "Почти. Пара фраз ещё жёсткие."
    else:
        ending = "Собеседник запутался. Можно ещё раз, мягче."
    return {
        "score": score,
        "out_of": len(beats),
        "ending": ending,
        "xp": grant,
        "best_score": row.best_score,
        "user": serialize_user(session, user),
    }


def games_home(session: Session, user: User, wide: bool = False) -> dict:
    row = session.scalar(
        select(GameResult).where(
            GameResult.user_id == user.id,
            GameResult.game == "memory",
            GameResult.scene == "",
        )
    )
    return {
        "premium": is_premium(user),
        "memory": {
            "pairs": memory_pairs(user, 8 if wide else 6),
            "best_score": row.best_score if row else 0,
            "best_moves": row.best_moves if row else 0,
            "xp_total": row.xp_total if row else 0,
        },
        "scenes": [
            {
                "id": scene["id"],
                "title": scene["title"],
                "blurb": scene["blurb"],
                "free": scene["free"],
                "locked": not scene["free"] and not is_premium(user),
                "best_score": _best(session, user, scene["id"]),
            }
            for scene in SCENES
        ],
    }


def _best(session: Session, user: User, scene_id: str) -> int:
    row = session.scalar(
        select(GameResult).where(
            GameResult.user_id == user.id,
            GameResult.game == "dialogue",
            GameResult.scene == scene_id,
        )
    )
    return row.best_score if row else 0
