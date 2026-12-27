from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import sessionmaker

from app import db, studio
from app.analytics import learning_metrics
from app.daily import daily_tasks, finish_daily
from app.ids import DEMO_ID_BASE
from app.london_trip import exercise
from app.models import Progress, TripStop, User, XpEvent


START = datetime(2026, 6, 12)  # Yesterday at midnight UTC.
END = START + timedelta(days=1)
TICK = timedelta(microseconds=1)


def learner(session, key, days):
    user = User(telegram_id=key, referral_code=f"R{key}", created_at=START - timedelta(days=days),
                language="en", mascot="parrot", onboarded=True, timezone="Europe/Moscow")
    session.add(user)
    session.flush()
    return user


def test_daily_and_trip_use_actual_utc_time_and_replays_keep_first_stamp(session, monkeypatch):
    daily = learner(session, 201, 7)
    explorer = learner(session, 202, 30)
    stamp = END - TICK  # Already the next calendar day in Moscow.
    answers = {task["id"]: task["answer"] for task in daily_tasks("en", END.date())}
    assert finish_daily(session, daily, answers, stamp)["xp"] == 8
    assert finish_daily(session, daily, answers, END)["xp"] == 0
    award = session.scalars(select(XpEvent).filter_by(user_id=daily.id)).one()
    assert award.created_at == stamp and award.reason == "daily:2026-06-13"

    monkeypatch.setattr(studio, "naive_utc", lambda: stamp)
    step = studio.trip(session, explorer)
    for i in range(studio.TOTAL):
        answer = exercise(i, step["levels"][i % 3])["answer"]
        step = studio.trip(session, explorer, "answer", step["token"], answer)
    assert explorer.last_study_at == stamp
    stamp = END
    step = studio.trip(session, explorer, "restart", step["token"])
    for i in range(3):
        answer = exercise(i, step["levels"][i % 3])["answer"]
        step = studio.trip(session, explorer, "answer", step["token"], answer)
    first = session.get(TripStop, (explorer.id, "london", 1))
    assert first.day == END.date() and first.completed_at == END - TICK
    assert not explorer.xp

    metrics = learning_metrics(session, END)
    assert metrics["retention"]["d7"] == metrics["retention"]["d30"] == {
        "cohort": 1, "returned": 1, "percent": 100.0,
    }
    assert metrics["completed_lessons"] == metrics["first_lesson_users"] == 0


def test_retention_deduplicates_activity_and_ignores_local_dates_and_unrelated_xp(session):
    active = learner(session, 301, 1)
    outside = learner(session, 302, 1)
    guest = learner(session, DEMO_ID_BASE, 1)
    active.last_study_at = END
    session.add_all([
        Progress(user_id=active.id, node_id="en-1-vocab", completed_at=START),
        XpEvent(user_id=active.id, reason="daily:2026-06-12", amount=8, created_at=START),
        TripStop(user_id=active.id, city="london", stop=1, day=START.date(), completed_at=START),
        Progress(user_id=outside.id, node_id="en-1-vocab", completed_at=START - TICK),
        XpEvent(user_id=outside.id, reason="daily:2026-06-12", amount=8, created_at=END),
        XpEvent(user_id=outside.id, reason="quest:talk:2026-06-12", amount=8, created_at=START),
        TripStop(user_id=outside.id, city="london", stop=1, day=START.date()),
        TripStop(user_id=outside.id, city="london", stop=2, day=START.date(), completed_at=END),
        TripStop(user_id=guest.id, city="london", stop=1, day=START.date(), completed_at=START),
    ])
    session.commit()
    # This is still June 12 in the reporting caller's timezone.
    now = END.replace(tzinfo=timezone.utc).astimezone(timezone(timedelta(hours=-5)))
    result = learning_metrics(session, now)["retention"]
    assert result["d1"] == {"cohort": 2, "returned": 1, "percent": 50.0}
    assert result["d7"]["percent"] is None


def test_existing_trip_stamps_keep_their_local_date_without_inventing_a_timestamp(monkeypatch):
    engine = create_engine("sqlite://")
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(db, "get_engine", lambda: engine)
    monkeypatch.setattr(db, "SessionLocal", factory)
    User.__table__.create(engine)
    with factory.begin() as session:
        user_id = learner(session, 401, 1).id
        session.execute(text("""CREATE TABLE trip_stops (
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            city VARCHAR(24) NOT NULL, stop INTEGER NOT NULL, day DATE NOT NULL,
            PRIMARY KEY (user_id, city, stop))"""))
        session.execute(text("INSERT INTO trip_stops VALUES (:user, 'london', 1, '2026-06-12')"),
                        {"user": user_id})
    db.init_db()
    db.init_db()
    column = next(col for col in inspect(engine).get_columns("trip_stops") if col["name"] == "completed_at")
    assert column["nullable"] and column["default"] is None
    with factory() as session:
        saved = session.scalars(select(TripStop)).one()
        assert (saved.user_id, saved.city, saved.stop, saved.day, saved.completed_at) == (
            user_id, "london", 1, START.date(), None,
        )
        assert learning_metrics(session, END)["retention"]["d1"]["returned"] == 0
    engine.dispose()
