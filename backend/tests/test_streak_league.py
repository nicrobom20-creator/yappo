from datetime import datetime, timedelta, timezone

from app.league import band_for, league_payload
from app.models import User, XpEvent
from app.reminders import streak_is_at_risk
from app.services import grant_weekly_freeze


def test_evening_streak_ping_is_once_a_day():
    now = datetime(2026, 12, 2, 17, 30, tzinfo=timezone.utc)  # 20:30 in Moscow
    yesterday = now.date() - timedelta(days=1)
    assert streak_is_at_risk(streak=4, last_study_date=yesterday, last_ping=None, timezone="Europe/Moscow", now=now)
    assert not streak_is_at_risk(streak=4, last_study_date=now.astimezone(timezone.utc).date(), last_ping=None, timezone="Europe/Moscow", now=now)
    morning = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)
    assert not streak_is_at_risk(streak=4, last_study_date=yesterday, last_ping=None, timezone="Europe/Moscow", now=morning)
    assert not streak_is_at_risk(streak=0, last_study_date=yesterday, last_ping=None, timezone="Europe/Moscow", now=now)
    today = now.astimezone(timezone(timedelta(hours=3))).date()
    assert not streak_is_at_risk(streak=4, last_study_date=yesterday, last_ping=today, timezone="Europe/Moscow", now=now)


def test_premium_gets_one_freeze_per_week(session):
    user = User(
        telegram_id=7701,
        referral_code="frz7701",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        premium_until=datetime(2026, 12, 20),
        boost_freeze=0,
    )
    session.add(user)
    session.commit()
    assert grant_weekly_freeze(user, datetime(2026, 12, 2, 12, 0)) is True
    assert user.boost_freeze == 1
    user.boost_freeze = 0
    assert grant_weekly_freeze(user, datetime(2026, 12, 3, 12, 0)) is False
    assert user.boost_freeze == 0


def test_league_says_when_you_move(session):
    user = User(
        telegram_id=7702,
        referral_code="lg7702",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        last_league="bronze",
    )
    session.add(user)
    session.commit()
    session.add(XpEvent(user_id=user.id, amount=80, reason="lesson", created_at=datetime.utcnow()))
    session.commit()
    payload = league_payload(session, user)
    assert payload["code"] == "silver"
    assert payload["movement"] == "up"
    again = league_payload(session, user)
    assert again["movement"] == ""
    assert band_for(0)[1] == "bronze"
