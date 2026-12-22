"""Five shared questions. A friend can join with a code, or you face a shadow that scores 2."""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.locking import locked_row
from app.models import Duel, GameResult, User
from app.course_workshop import DIALOGUES, TOPICS
from app.practice import PLACEMENT
from app.services import ServiceError

ROUNDS = PLACEMENT
SHADOW = 2


def rounds(language: str) -> list[dict]:
    if not language or language == "en":
        return ROUNDS
    # Keep even in-flight duels independent of how each lesson is practiced.
    # Preserve the original five ids, learner turns and distractor sets.
    joiner = "" if language == "zh" else " "
    turns = [row[1].replace("|", joiner) for row in DIALOGUES[language]]
    return [
        dict(id=f"{language}-workshop-{slug}", prompt=f"Как сказать «{ru}»?",
             options=[turns[(i + offset) % len(turns)] for offset in (0, 1, 3, 5)],
             answer=turns[i])
        for i, (slug, _, _, ru, _) in enumerate(TOPICS[:5])
    ]


def questions(language: str = "en") -> list[dict]:
    result = []
    for item in rounds(language):
        options = list(item["options"])
        secrets.SystemRandom().shuffle(options)
        result.append(dict(id=item["id"], prompt=item["prompt"], options=options))
    return result


def score_answers(answers: dict, language: str = "en") -> int:
    total = 0
    for item in rounds(language):
        if (answers or {}).get(item["id"]) == item["answer"]:
            total += 1
    return total


def create_duel(session: Session, user: User) -> Duel:
    for _ in range(6):
        code = secrets.token_hex(3)
        if session.scalar(select(Duel.id).where(Duel.code == code)) is None:
            row = Duel(code=code, host_id=user.id, language=user.language or "en")
            session.add(row)
            session.flush()
            return row
    raise ServiceError(500, "Не удалось открыть дуэль")


def join_duel(session: Session, user: User, code: str) -> Duel:
    row = locked_row(session, Duel, Duel.code == (code or "").strip().lower())
    if row is None:
        raise ServiceError(404, "Такой дуэли нет")
    if row.language != (user.language or "en"):
        raise ServiceError(409, "Выбери тот же язык, что и друг, и зайди снова")
    if row.host_id == user.id:
        return row
    if row.guest_id and row.guest_id != user.id:
        raise ServiceError(409, "Дуэль уже занята")
    row.guest_id = user.id
    return row


def submit_duel(session: Session, user: User, code: str, answers: dict) -> dict:
    row = join_duel(session, user, code)
    points = score_answers(answers, user.language)
    if user.id == row.host_id:
        if row.host_score is None:
            row.host_score = points
    elif user.id == row.guest_id:
        if row.guest_score is None:
            row.guest_score = points
    else:
        raise ServiceError(403, "Ты не в этой дуэли")
    points = row.host_score if user.id == row.host_id else row.guest_score
    prize = _settle(session, row)
    if row.host_score != row.guest_score and points != max(row.host_score or 0, row.guest_score or 0):
        prize = 0
    return {**_view(row, user), "your_score": points, "prize": prize}


def shadow_duel(session: Session, user: User, answers: dict) -> dict:
    points = score_answers(answers, user.language)
    won = points > SHADOW
    prize = 15 if won else 5 if points == SHADOW else 0
    from app.clock import naive_utc

    user = locked_row(session, User, User.id == user.id)
    today = naive_utc().date()
    record = session.scalar(select(GameResult).filter_by(user_id=user.id, game="shadow", scene=""))
    if record is None:
        record = GameResult(user_id=user.id, game="shadow", scene="")
        session.add(record)
    if record.last_xp_on == today:
        prize = 0
    if prize:
        record.last_xp_on = today
        user.coins = (user.coins or 0) + prize
    return {"your_score": points, "shadow": SHADOW, "prize": prize, "won": won}


def _settle(session: Session, row: Duel) -> int:
    if row.settled or row.host_score is None or row.guest_score is None or row.guest_id is None:
        return 0
    players = {uid: locked_row(session, User, User.id == uid) for uid in sorted([row.host_id, row.guest_id])}
    host, guest = players[row.host_id], players[row.guest_id]
    prize = 0
    if row.host_score > row.guest_score and host:
        host.coins = (host.coins or 0) + 15
        prize = 15
    elif row.guest_score > row.host_score and guest:
        guest.coins = (guest.coins or 0) + 15
        prize = 15
    else:
        if host:
            host.coins = (host.coins or 0) + 5
        if guest:
            guest.coins = (guest.coins or 0) + 5
        prize = 5
    row.settled = True
    return prize


def _view(row: Duel, user: User) -> dict:
    return {
        "code": row.code,
        "host": row.host_id == user.id,
        "host_score": row.host_score,
        "guest_score": row.guest_score,
        "ready": row.guest_id is not None,
        "settled": bool(row.settled),
    }
