"""Weekly leagues from XP earned in the last seven days."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.ranking import weekly_board
from app.models import User, XpEvent

BANDS = (
    (0, "bronze", "Бронза", 50),
    (50, "silver", "Серебро", 150),
    (150, "gold", "Золото", 400),
    (400, "diamond", "Алмаз", None),
)


def band_for(weekly: int) -> tuple[int, str, str, int | None]:
    current = BANDS[0]
    for row in BANDS:
        if weekly >= row[0]:
            current = row
    return current


def league_payload(session: Session, user: User) -> dict:
    now = naive_utc()
    mine = session.scalar(select(func.sum(XpEvent.amount)).where(
        XpEvent.user_id == user.id, XpEvent.created_at >= now - timedelta(days=7),
        XpEvent.created_at <= now)) or 0
    floor, code, title, nxt = band_for(mine)
    peers = weekly_board(session, user, now, floor=floor, ceiling=nxt)
    order = [item[1] for item in BANDS]
    previous = user.last_league or ""
    movement = ""
    if previous in order and previous != code:
        movement = "up" if order.index(code) > order.index(previous) else "down"
    if previous != code:
        user.last_league = code
        session.commit()
    return {
        "code": code,
        "title": title,
        "weekly_xp": mine,
        "floor": floor,
        "next": nxt,
        "movement": movement,
        "board": peers,
    }
