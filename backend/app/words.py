"""FSRS schedules measured in local study days, with immediate in-session retries."""
from datetime import timedelta, timezone
from hashlib import sha256

from fsrs import Card, Rating, Scheduler
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.locking import locked_row
from app.models import WordCard, WordMemory, User
from app.services import ServiceError, _today

# The existing calendar and reminders operate in days. Keep short retries in
# the queue, then let FSRS estimate the next interval once the card is recalled.
SCHEDULER = Scheduler(learning_steps=(), relearning_steps=(), enable_fuzzing=False)
RATINGS = {"again": Rating.Again, "hard": Rating.Hard, "good": Rating.Good, "easy": Rating.Easy}


def _review(row, memory, grade, now):
    card = Card.from_json(memory.state) if memory and memory.state else Card(card_id=row.id)
    updated, _ = SCHEDULER.review_card(card, RATINGS[grade], review_datetime=now)
    days = 0 if grade == "again" else max(1, (updated.due - now).days)
    return updated, days


def save_word(session: Session, user: User, front: str, back: str, *, missed: bool = False,
              keep_existing: bool = False) -> dict:
    front_n, back_n = (front or "").strip()[:180], (back or "").strip()[:180]
    if not front_n or not back_n:
        raise ServiceError(400, "Нужны слово и перевод")
    today = _today(user)
    # Keep the legacy unique(user_id, front) index. For a cross-language
    # homograph use a separate storage key and retain its exact display text.
    key = front_n
    for _ in range(2):
        row = locked_row(session, WordCard, (WordCard.user_id == user.id) & (WordCard.front == key))
        memory = session.get(WordMemory, row.id, populate_existing=True) if row else None
        if row is None or (not memory and row.back == back_n):
            break
        if memory and (memory.term or row.front) == front_n and (
            memory.language == user.language or (not memory.language and row.back == back_n)
        ):
            break
        # Keep a readable term even if a previous release opens the same DB.
        suffix = f" [{(user.language or 'und').upper()}]"
        if len(front_n) + len(suffix) > 180:
            suffix = "…" + sha256(front_n.encode()).hexdigest()[:12] + suffix
        key = front_n[:180-len(suffix)] + suffix
    else:
        raise ServiceError(409, "Не удалось различить карточки")
    if row is None:
        row = WordCard(user_id=user.id, front=key, back=back_n, box=1, due=today)
        session.add(row)
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            raise ServiceError(409, "Уже в списке") from None
    if memory is None:
        memory = WordMemory(card_id=row.id, language=user.language, version=0,
                            term=front_n if key != front_n else None)
        session.add(memory)
    if row.back != back_n and not keep_existing:
        row.back = back_n
        memory.language = user.language
        memory.state = None
        missed = True
    if missed:
        row.box, row.due = 1, today
        memory.version += 1
    session.flush()
    return _card(row, memory)


def due_words(session: Session, user: User, limit: int = 20) -> list[dict]:
    rows = session.execute(
        select(WordCard, WordMemory).outerjoin(WordMemory)
        .where(WordCard.user_id == user.id, WordCard.due <= _today(user))
        .order_by(WordCard.due, WordCard.id).limit(limit)
    )
    return [_card(row, memory) for row, memory in rows]


def grade_word(session: Session, user: User, card_id: int, ok: bool = True, *,
               grade: str | None = None, version: int | None = None) -> dict:
    row = locked_row(session, WordCard, (WordCard.id == card_id) & (WordCard.user_id == user.id))
    if row is None:
        raise ServiceError(404, "Слова нет")
    memory = session.get(WordMemory, card_id, populate_existing=True)
    now = naive_utc().replace(tzinfo=timezone.utc)
    today = _today(user, now)
    if grade is None:
        grade = "good" if ok else "again"
    elif grade not in RATINGS or version is None:
        raise ServiceError(422, "Обнови карточку и выбери оценку")
    if row.due > today or (version is not None and version != (memory.version if memory else 0)):
        return _card(row, memory)
    if memory is None:
        memory = WordMemory(card_id=row.id, version=0)
        session.add(memory)
    updated, days = _review(row, memory, grade, now)
    memory.state = updated.to_json()
    memory.version += 1
    row.box = min(5, row.box + 1) if days else 1
    row.due = today + timedelta(days=days)
    session.flush()
    return _card(row, memory)


def _card(row, memory) -> dict:
    now = naive_utc().replace(tzinfo=timezone.utc)
    return dict(id=row.id, front=memory.term if memory and memory.term else row.front, back=row.back, box=row.box, due=row.due.isoformat(),
                version=memory.version if memory else 0, language=memory.language if memory else None,
                intervals={grade: _review(row, memory, grade, now)[1] for grade in RATINGS})
