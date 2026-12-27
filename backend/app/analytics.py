"""Read-only metrics over existing deduplicated facts. All time boundaries are UTC."""
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import case, func, or_, select

from app.clock import naive_utc
from app.content import LANGUAGES, ordered_nodes
from app.ids import DEMO_ID_BASE
from app.models import CityTrip, DailyPractice, Payment, Progress, TripStop, User, XpEvent


CAMPAIGNS = {
    "ad_studio": "Сайт студии",
    "ad_channel": "Канал Yappo",
    "ad_story": "Видео",
    "ad_friend": "Поделиться",
    "ad_qr": "QR-код",
}


def telegram_account():
    return (User.telegram_id > 0) & (User.telegram_id < DEMO_ID_BASE)


def registered():
    """Includes linked email profiles, excludes anonymous device sessions."""
    return telegram_account() | (User.email.is_not(None) & (User.email != ""))


def lesson_ids():
    return [node["id"] for code in LANGUAGES for node in ordered_nodes(code) if node["kind"] == "lesson"]


def campaign_funnel(session, lessons):
    """First Telegram start only. Multiple lessons by one user still count once."""
    learners = select(Progress.user_id).where(Progress.node_id.in_(lessons)).distinct().subquery()
    rows = session.execute(
        select(User.acquisition_source, func.count(User.id),
               func.count(case((User.onboarded.is_(True), 1))), func.count(learners.c.user_id))
        .outerjoin(learners, learners.c.user_id == User.id)
        .where(User.acquisition_source.in_(CAMPAIGNS), User.telegram_id > 0, User.telegram_id < DEMO_ID_BASE)
        .group_by(User.acquisition_source).order_by(User.acquisition_source)
    )
    return [dict(source=source, label=CAMPAIGNS[source], registered=count, onboarded=ready, learned=learned)
            for source, count, ready, learned in rows]


def revenue(session):
    amounts = {"RUB": Decimal(0), "XTR": Decimal(0)}
    invalid = 0
    rows = session.execute(select(Payment.currency, Payment.amount).where(
        Payment.status == "paid", Payment.is_test.is_(False)).execution_options(yield_per=500))
    for currency, raw in rows:
        try:
            value = Decimal(raw)
            if (currency not in amounts or not value.is_finite() or value < 0
                    or (currency == "XTR" and value != value.to_integral_value())):
                invalid += 1
                continue
            amounts[currency] += value
        except ArithmeticError:
            invalid += 1
    return {"revenue_rub": float(amounts["RUB"]), "stars_received": int(amounts["XTR"]),
            "invalid_payments": invalid}


def pilot_metrics(session):
    # No names or identifiers. Exclude synthetic device accounts from pilot counts.
    real = registered()
    series = []
    for model, condition in (
        (CityTrip, CityTrip.city == "london"),
        (TripStop, (TripStop.city == "london") & (TripStop.stop == 1)),
        (TripStop, (TripStop.city == "london") & (TripStop.stop == 3)),
        (DailyPractice, DailyPractice.first_result.is_not(None)),
        (DailyPractice, DailyPractice.passed.is_(True)),
    ):
        series.append(select(func.count(func.distinct(model.user_id))).select_from(model)
                      .join(User, User.id == model.user_id).where(real,condition).scalar_subquery())
    counts = session.execute(select(*series)).one()
    return dict(zip(("opened", "first", "finished", "daily", "passed"), counts, strict=True))


def learning_metrics(session, now):
    now = naive_utc(now)
    active = session.execute(select(*[
        func.count(case((User.last_study_at >= now - timedelta(days=span), 1)))
        for span in (1, 7, 30)
    ]).where(registered(), User.last_study_at <= now)).one()
    lessons = lesson_ids()
    completed, learners = session.execute(select(func.count(), func.count(func.distinct(Progress.user_id)))
                                         .join(User, User.id == Progress.user_id)
                                         .where(registered(), Progress.node_id.in_(lessons))).one()
    total = session.scalar(select(func.count(User.id)).where(registered()))
    # Count each registered learner once, even across several kinds of study.
    # The daily reward's reason and the trip stamp's day use local dates.
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday = end - timedelta(days=1)
    returned = or_(
        select(1).where(Progress.user_id == User.id,
                        Progress.completed_at >= yesterday, Progress.completed_at < end).exists(),
        select(1).where(XpEvent.user_id == User.id, XpEvent.reason.startswith("daily:"), XpEvent.amount > 0,
                        XpEvent.created_at >= yesterday, XpEvent.created_at < end).exists(),
        select(1).where(TripStop.user_id == User.id,
                        TripStop.completed_at >= yesterday, TripStop.completed_at < end).exists(),
    )
    retention = {}
    for days in (1, 7, 30):
        start = yesterday - timedelta(days=days)
        cohort, retained = session.execute(select(func.count(User.id), func.count(case((returned, 1))))
                                           .where(registered(), User.created_at >= start, User.created_at < start + timedelta(days=1))).one()
        retention[f"d{days}"] = {"cohort": cohort, "returned": retained,
                                 "percent": round(100 * retained / cohort, 1) if cohort else None}
    return dict(first_lesson_users=learners, pilot=pilot_metrics(session), dau=active[0], wau=active[1], mau=active[2], completed_lessons=completed,
                first_lesson_percent=round(100 * learners / total, 1) if total else None,
                campaigns=campaign_funnel(session, lessons), retention=retention)
