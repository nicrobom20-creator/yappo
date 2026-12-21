from datetime import date, datetime, timezone

from app.daily import daily_tasks, finish_daily
from app.models import UsageDay, User
from app.security import sign_session
from app.services import _mark_studied


def _user(session, telegram_id=880, **extra):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"dy{telegram_id}",
        first_name="Аня",
        language=extra.pop("language", "en"),
        mascot="parrot",
        onboarded=True,
        timezone="Europe/Moscow",
        **extra,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def test_daily_set_is_short_and_stable_for_the_day():
    tasks = daily_tasks("en", date(2026, 6, 1))
    assert 3 <= len(tasks) <= 4
    assert daily_tasks("en", date(2026, 6, 1)) == tasks
    assert {item["kind"] for item in tasks} <= {"choice", "build"}
    assert all(item["answer"] and item["prompt"] for item in tasks)


def test_daily_keeps_the_streak_without_spending_the_free_lesson(session):
    user = _user(session)
    today = date(2026, 6, 2)
    session.add(UsageDay(user_id=user.id, day=today, lessons=3))
    session.commit()
    tasks = daily_tasks("en", today)
    answers = {item["id"]: item["answer"] for item in tasks}
    moment = datetime(2026, 6, 2, 9, 0, tzinfo=timezone.utc)
    result = finish_daily(session, user, answers, now=moment)
    assert result["correct"] == len(tasks)
    assert result["counted_for_streak"] is True
    assert result["used_free_lesson"] is False
    assert result["lessons_today"] == 3
    assert result["user"]["streak"] == 1
    session.refresh(user)
    assert user.streak == 1
    row = session.query(UsageDay).filter_by(user_id=user.id, day=today).one()
    assert row.lessons == 3


def test_one_free_freeze_bridges_a_single_missed_day(session):
    user = _user(session, 881)
    user.streak = 4
    user.last_study_date = date(2026, 6, 1)
    session.commit()
    _mark_studied(user, datetime(2026, 6, 3, 10, 0), date(2026, 6, 3))
    assert user.streak == 5
    assert user.streak_freeze_week == "2026-W23"
    user.boost_freeze = 1
    _mark_studied(user, datetime(2026, 6, 5, 10, 0), date(2026, 6, 5))
    assert user.streak == 6
    assert user.boost_freeze == 0
    _mark_studied(user, datetime(2026, 6, 7, 10, 0), date(2026, 6, 7))
    assert user.streak == 1


def test_daily_route_requires_a_user(client):
    assert client.get("/api/daily").status_code == 401
    from app.db import SessionLocal

    db = SessionLocal()
    user = User(
        telegram_id=882,
        referral_code="dy882",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        timezone="Europe/Moscow",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = sign_session(user.id, "test-secret")
    db.close()
    opened = client.get("/api/daily", headers={"Authorization": f"Bearer {token}"})
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert body["minutes"] == 2
    assert body["uses_free_limit"] is False
    assert body["counts_toward_streak"] is True
    assert 3 <= len(body["tasks"]) <= 4
