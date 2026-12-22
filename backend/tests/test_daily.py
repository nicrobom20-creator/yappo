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


def test_daily_no_answer_leaks_all_languages_and_days(session):
    from app.course_workshop import DIALOGUES
    from app.daily import daily_payload
    from app.content import scene_script
    user = _user(session, 889)
    for language in DIALOGUES:
        user.language = language
        for day in range(1, 25):
            moment = datetime(2026, 6, day, 9, tzinfo=timezone.utc)
            public = daily_payload(user, moment)
            tasks = daily_tasks(language, moment.date())
            assert scene_script(language, public["tasks"][-1]["scene"])
            for view, task in zip(public["tasks"], tasks):
                assert "answer" not in view and "hint" not in view
                if task["kind"] == "choice":
                    assert len(set(view["options"])) == 4 and task["answer"] in view["options"]
                else:
                    assert 2 <= len(view["parts"]) <= 5
                    assert sorted(view["parts"]) == sorted(task["parts"])


def test_daily_requires_valid_answers_and_rewards_only_once(session):
    from app.services import ServiceError
    import pytest
    user = _user(session, 888)
    now = datetime(2026, 6, 2, 9, tzinfo=timezone.utc)
    tasks = daily_tasks(user.language, now.date())
    answers = {t["id"]: t["answer"] for t in tasks}
    for invalid in ({}, {**answers, tasks[0]["id"]: ""}, {**answers, tasks[-1]["id"]: "abc"}):
        with pytest.raises(ServiceError):
            finish_daily(session, user, invalid, now)
    wrong = dict(answers)
    for task in tasks[:3]:
        wrong[task["id"]] = next(v for v in task["options"] if v != task["answer"])
    failed = finish_daily(session, user, wrong, now)
    assert not failed["counted_for_streak"] and failed["xp"] == 0 and not user.last_study_at
    assert finish_daily(session, user, answers, now)["xp"] == 8
    assert finish_daily(session, user, answers, now)["xp"] == 0
    assert user.xp == 8 and user.streak == 1


def test_daily_concurrent_submit(client):
    from concurrent.futures import ThreadPoolExecutor
    from app.db import SessionLocal
    from app.services import _today
    with SessionLocal() as db:
        user = _user(db, 8811)
        token = sign_session(user.id, "test-secret")
        tasks = daily_tasks(user.language, _today(user, datetime.now(timezone.utc)))
    answers = {task["id"]: task["answer"] for task in tasks}

    def submit(_):
        r = client.post("/api/daily/complete", headers={"Authorization": f"Bearer {token}"},
                        json={"answers": answers})
        assert r.status_code == 200
        return r.json()["xp"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(submit, range(4))) == [0, 0, 0, 8]


def test_week_keeps_daily_practice_after_midnight_and_counts_each_day_once(session):
    from datetime import timedelta
    from app.daily import daily_payload
    from app.engagement import week_dots

    user = _user(session)
    first = datetime(2026, 6, 2, 20, 45, tzinfo=timezone.utc)
    tomorrow = first + timedelta(minutes=30)  # 00:15 in Moscow
    answers = {item["id"]: item["answer"] for item in daily_tasks("en", first.date())}
    result = finish_daily(session, user, answers, first)
    assert result["user"]["home"]["week"]["daily_done"]
    assert result["next_topic"] == daily_payload(user, tomorrow)["topic"]
    second_day = first.date() + timedelta(days=1)
    assert not week_dots(session, user, second_day)["daily_done"]
    answers = {item["id"]: item["answer"] for item in daily_tasks("en", second_day)}
    finish_daily(session, user, answers, tomorrow)
    session.add(UsageDay(user_id=user.id, day=second_day, lessons=1))
    session.commit()
    week = week_dots(session, user, second_day)
    assert week["daily_done"] and week["done"] == 2
    assert [dot["done"] for dot in week["days"]] == [False] * 5 + [True, True]
    assert week_dots(session, user, second_day + timedelta(days=7))["done"] == 0
