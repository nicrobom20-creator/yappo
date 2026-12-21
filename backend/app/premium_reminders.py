"""Daily Premium renewal notes. One send per expiry and kind, even across restarts."""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import PremiumReminder, User
from app.premium_text import reminder_kind, reminder_text
from app.services import DEMO_ID_BASE

logger = logging.getLogger("yappo.premium")


def _real_users(session: Session) -> list[User]:
    return list(session.scalars(
        select(User).where(
            User.premium_until.is_not(None),
            User.telegram_id > 0,
            User.telegram_id < DEMO_ID_BASE,
        )
    ))


def due_reminders(session: Session, now: datetime) -> list[tuple[User, str, str]]:
    """Reminders that are due and have not been recorded yet."""
    due: list[tuple[User, str, str]] = []
    for user in _real_users(session):
        if user.reminders_on is False:
            continue
        kind = reminder_kind(now, user.premium_until, user.timezone)
        if not kind:
            continue
        until_key = user.premium_until.isoformat() if user.premium_until else ""
        already = session.scalar(
            select(PremiumReminder.id).where(
                PremiumReminder.user_id == user.id,
                PremiumReminder.until_key == until_key,
                PremiumReminder.kind == kind,
            )
        )
        if already is not None:
            continue
        due.append((user, kind, reminder_text(kind)))
    return due


def claim_reminder(session: Session, user: User, kind: str) -> bool:
    """Reserve this reminder. False when it was already sent for this expiry."""
    if user.premium_until is None:
        return False
    session.add(PremiumReminder(
        user_id=user.id,
        until_key=user.premium_until.isoformat(),
        kind=kind,
    ))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return False
    return True


def release_reminder(session: Session, user: User, kind: str) -> None:
    """Drop a claim when Telegram did not accept the message, so the next hour can retry."""
    if user.premium_until is None:
        return
    row = session.scalar(
        select(PremiumReminder).where(
            PremiumReminder.user_id == user.id,
            PremiumReminder.until_key == user.premium_until.isoformat(),
            PremiumReminder.kind == kind,
        )
    )
    if row is None:
        return
    session.delete(row)
    session.commit()
