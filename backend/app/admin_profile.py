"""Private, read-only per-account aggregates. Never fetch conversations or payment credentials."""

import re
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics import CAMPAIGNS
from app.content import LANGUAGES, NODES
from app.models import Achievement, Mistake, Payment, Progress, UsageDay, User, WordCard


_LESSONS = {
    key: f"{LANGUAGES[node['language']]['name']} · {node['title']}"
    for key, node in NODES.items() if node["kind"] == "lesson"
}


def source_label(user: User) -> str:
    if user.referred_by_id:
        return "Приглашение друга"
    # A partner_id alone can come from redeeming a promo long after signup.
    if user.partner_link_id:
        return "Партнёрская ссылка"
    return CAMPAIGNS.get(user.acquisition_source, "Не указан")


def _payments(session: Session, user_id: int) -> dict:
    """Paid purchases by this account, including gifts bought, excluding refunds and tests."""
    rub = Decimal(0)
    stars = paid = invalid = 0
    rows = session.execute(
        select(Payment.currency, Payment.amount)
        .where(Payment.user_id == user_id, Payment.status == "paid", Payment.is_test.is_(False))
        .execution_options(yield_per=250)
    )
    for currency, raw in rows:
        # Legacy amounts are strings. Do not silently round or convert bad amounts.
        if not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", raw or ""):
            invalid += 1
            continue
        amount = Decimal(raw)
        if currency == "RUB" and amount > 0:
            rub += amount
        elif currency == "XTR" and amount > 0 and amount == int(amount):
            stars += int(amount)
        else:
            invalid += 1
            continue
        paid += 1
    return dict(paid_count=paid, paid_rub=format(rub, ".2f"), paid_stars=stars, invalid_payments=invalid)


def profile_facts(session: Session, user: User) -> dict:
    """Three scoped queries, independent of how many lessons or days the user has."""
    uid = user.id
    achievements, words, review, chats, seconds, turns = session.execute(select(
        select(func.count()).where(Achievement.user_id == uid).scalar_subquery(),
        select(func.count()).where(WordCard.user_id == uid).scalar_subquery(),
        select(func.count()).where(Mistake.user_id == uid, Mistake.misses > 0).scalar_subquery(),
        func.sum(UsageDay.chats),
        func.sum(UsageDay.call_seconds),
        # Quota, not wall time. One call turn consumes 12 seconds, as in studio.journal.
        func.sum(UsageDay.call_seconds // 12),
    ).where(UsageDay.user_id == uid)).one()

    # Progress is unique by (user_id, node_id). Window totals include all completed
    # course lessons even though only the three latest rows leave the database.
    lessons = session.execute(
        select(Progress.node_id, Progress.completed_at, Progress.xp, Progress.mistakes,
               func.count().over().label("total"), func.sum(Progress.mistakes).over().label("errors"))
        .where(Progress.user_id == uid, Progress.node_id.in_(_LESSONS))
        .order_by(Progress.completed_at.desc(), Progress.id.desc())
        .limit(3)
    ).all()
    return {
        "source_label": source_label(user),
        "lessons_completed": lessons[0].total if lessons else 0,
        "lesson_mistakes": lessons[0].errors if lessons else 0,
        "recent_lessons": [
            dict(title=_LESSONS[row.node_id], completed_at=row.completed_at.isoformat(),
                 xp=row.xp, mistakes=row.mistakes)
            for row in lessons
        ],
        "achievements": achievements,
        "words": words,
        "review_phrases": review,
        "chats": chats or 0,
        "call_seconds": seconds or 0,
        "call_turns": turns or 0,
        **_payments(session, uid),
    }
