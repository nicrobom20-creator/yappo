from datetime import datetime, timedelta, timezone

from sqlalchemy import event, select

from app.daily import daily_tasks, finish_daily
from app.london_trip import exercise
from app.models import DailyPractice, Progress, TripStop, UsageDay, User
from app.services import complete_lesson, complete_story, usage_view
from app.studio import trip


def learner(session, key=7411):
    user = User(telegram_id=key, referral_code=f"today{key}", language="en", mascot="parrot",
                onboarded=True, timezone="Europe/London")
    session.add(user)
    session.commit()
    return user


def test_story_only_day_and_language_switch_in_journal_and_week(session):
    from app.engagement import week_dots
    from app.studio import journal

    user = learner(session)
    now = datetime(2026, 6, 2, 23, 15, tzinfo=timezone.utc)  # June 3 in London
    complete_story(session, user, "en-1-story", now)
    assert journal(session, user, now)["active"] == 1
    tomorrow = now + timedelta(days=1)
    day = datetime(2026, 6, 4).date()
    answers = {task["id"]: task["answer"] for task in daily_tasks("en", day)}
    finish_daily(session, user, answers, tomorrow)
    assert week_dots(session, user, day)["daily_done"] and journal(session, user, tomorrow)["active"] == 2
    user.language = "fr"
    session.commit()
    week = week_dots(session, user, day)
    assert week["done"] == 2 and not week["daily_done"]
    assert journal(session, user, tomorrow)["target"] == "/daily"
    answers = {task["id"]: task["answer"] for task in daily_tasks("fr", day)}
    assert finish_daily(session, user, answers, tomorrow)["xp"] == 0
    assert week_dots(session, user, day)["daily_done"]
    assert journal(session, user, tomorrow)["target"] == "/"


def test_study_today_counts_only_new_completions_and_successful_practice(session):
    user = learner(session)
    now = datetime(2026, 6, 2, 9, tzinfo=timezone.utc)
    empty = dict(stories=0, lessons=0, practices=0, stops=0)
    assert usage_view(session, user, now)["study_today"] == empty
    for _ in range(2):
        usage = complete_story(session, user, "en-1-story", now)["user"]["usage"]
        assert usage["study_today"] == {**empty, "stories": 1}
        assert usage["studied_minutes"] == usage["lessons"] == 0

    tasks = daily_tasks("en", now.date())
    answers = {task["id"]: task["answer"] for task in tasks}
    wrong = answers.copy()
    for task in tasks[:2]:
        wrong[task["id"]] = next(option for option in task["options"] if option != task["answer"])
    assert finish_daily(session, user, wrong, now)["user"]["usage"]["study_today"]["practices"] == 0
    for _ in range(2):
        usage = finish_daily(session, user, answers, now)["user"]["usage"]
        assert usage["study_today"] == dict(stories=1, practices=1, lessons=0, stops=0)
    assert session.scalar(select(UsageDay)) is None

    for _ in range(2):
        usage = complete_lesson(session, user, "en-1-vocab", mistakes=0, now=now)["user"]["usage"]
        assert usage["study_today"] == dict(stories=1, practices=1, lessons=1, stops=0)
        assert usage["lessons"] == 1 and usage["studied_minutes"] == 5
    assert usage_view(session, user, now + timedelta(days=1))["study_today"] == empty


def test_first_stops_count_without_spending_lessons_even_after_replay(session):
    user = learner(session)
    q = trip(session, user)
    for attempt in range(2):
        if attempt:
            q = trip(session, user, "restart", q["token"])
        for i in range(9):
            task = exercise(i, q["task"]["level"])
            q = trip(session, user, "answer", q["token"], task["answer"])
            if "user" in q:
                usage = q["user"]["usage"]
                assert usage["study_today"] == dict(stories=0, practices=0, lessons=0, stops=(i + 1) // 3)
        assert usage_view(session, user)["study_today"]["stops"] == 3
    assert session.scalar(select(UsageDay)) is None


def test_local_25_hour_day_one_query_no_double_counting_across_languages(session):
    user, other = learner(session), learner(session, 7412)
    # London switches from UTC+1 to UTC during 25 October 2026.
    now = datetime(2026, 10, 25, 23, 45, tzinfo=timezone.utc)
    start = datetime(2026, 10, 24, 23)
    end = datetime(2026, 10, 26)
    for key, when in [
        ("en-1-story", start - timedelta(seconds=1)), ("en-1-boss", start),
        ("it-1-final", end - timedelta(hours=1)), ("en-1-vocab", end),
    ]:
        session.add(Progress(user_id=user.id, node_id=key, completed_at=when))
    for lang in ("en", "fr", "it"):
        session.add(DailyPractice(user_id=user.id, language=lang, day=now.date(), tasks="[]", passed=lang != "it"))
    for owner, stop, day in [(user, 1, start.date()), (user, 2, now.date()), (user, 3, now.date()),
                              (other, 1, now.date())]:
        session.add(TripStop(user_id=owner.id, city="london", stop=stop, day=day))
    session.commit()
    session.refresh(user)
    statements = []

    @event.listens_for(session.connection(), "before_cursor_execute")
    def capture(conn, cursor, statement, params, context, many):
        statements.append(statement)

    usage = usage_view(session, user, now)
    assert len(statements) == 1 and statements[0].startswith("SELECT")
    assert usage["day"] == "2026-10-25"
    assert usage["study_today"] == dict(stories=2, practices=2, lessons=0, stops=2)
