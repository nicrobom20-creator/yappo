"""Rank in SQL before limiting. Use positions instead of public account identifiers."""
from datetime import timedelta

from sqlalchemy import func, or_, select, and_

from app.content import MASCOTS
from app.models import User, XpEvent


def weekly_board(session, user, now, *, friends=False, floor=0, ceiling=None):
    totals = (select(XpEvent.user_id, func.sum(XpEvent.amount).label("points"))
              .where(XpEvent.created_at >= now - timedelta(days=7), XpEvent.created_at <= now)
              .group_by(XpEvent.user_id).subquery())
    score = func.coalesce(totals.c.points, 0)
    position = func.row_number().over(order_by=(score.desc(), User.xp.desc(), User.id))
    visible = and_(User.private_profile.is_(False), User.kids_mode.is_(False),
                   User.age_band.notin_(["under14", "teen"]))
    query = (select(User.id, User.mascot, User.xp, User.streak, score.label("score"),
                    position.label("rank"))
             .outerjoin(totals, totals.c.user_id == User.id)
             .where(or_(User.id == user.id, visible), score >= floor))
    if ceiling is not None:
        query = query.where(score < ceiling)
    if friends:
        allowed = [User.id == user.id, User.referred_by_id == user.id]
        if user.referred_by_id:
            allowed.append(User.id == user.referred_by_id)
        query = query.where(or_(*allowed))
    ranked = query.subquery()
    rows = session.execute(select(ranked).where(
        or_(ranked.c.rank <= 20, ranked.c.id == user.id)).order_by(ranked.c.rank))
    return [{
        "rank": row.rank, "id": user.public_id if row.id == user.id else f"place-{row.rank}", "you": row.id == user.id,
        "name": "Вы" if row.id == user.id else f"Ученик {row.rank}",
        "mascot": row.mascot or "parrot", "mascot_name": MASCOTS.get(row.mascot, {}).get("name", "Яппо"),
        "weekly_xp": int(row.score), "xp": row.xp, "streak": row.streak,
    } for row in rows]
