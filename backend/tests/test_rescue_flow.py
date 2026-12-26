"""Evening practice, optional legacy requests and mutually exclusive streak rewards."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app import db, engagement, main
from app.content import LANGUAGES
from app.course_workshop import DIALOGUES
from app.engagement import rescue_steps
from app.models import Mistake, User, XpEvent
from app.security import sign_session

NOW = datetime(2026, 12, 14, 21, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize("language", LANGUAGES)
def test_four_turns_are_stable_and_correct_in_each_course(language):
    positions = [set() for _ in range(4)]
    separator = "" if language == "zh" else " "
    approved = {line.replace("|", separator) for row in DIALOGUES[language] for line in (row[1], row[3])}
    for delta in range(31):
        day = (NOW.date() + timedelta(days=delta)).isoformat()
        lesson = rescue_steps(language, day=day, user_id=73)
        assert lesson == rescue_steps(language, day=day, user_id=73)
        steps = lesson["steps"]
        assert len(steps) == len({row["prompt"] for row in steps}) == 4
        assert {row["answer"] for row in steps} == {0, 1, 2}
        for i, row in enumerate(steps):
            assert len(set(row["options"])) == 3
            assert set(row["options"]) <= approved
            assert row["meanings"][row["answer"]] == row["prompt"]
            assert row["context"]
            positions[i].add(row["answer"])
    assert all(indices == {0, 1, 2} for indices in positions)


@pytest.fixture()
def student(client, monkeypatch):
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)

    monkeypatch.setattr(main, "datetime", FixedClock)
    monkeypatch.setattr(engagement, "datetime", FixedClock)
    with db.SessionLocal() as session:
        user = User(telegram_id=911338, referral_code="r911338", first_name="Аня", language="zh",
                    mascot="parrot", onboarded=True, timezone="UTC", streak=4, coins=40,
                    last_study_date=NOW.date()-timedelta(days=1))
        session.add(user)
        session.commit()
        return {"Authorization": "Bearer " + sign_session(user.id, "test-secret")}


def test_only_correct_answers_complete_and_record_mistake_once(client, student):
    data = client.get("/api/shield", headers=student).json()
    assert data["shield"]["open"] and data["shield"]["eligible"]
    lesson = data["lesson"]
    answers = [step["answer"] for step in lesson["steps"]]
    first = answers.copy()
    first[0] = (first[0] + 1) % 3
    body = {"lesson_id": lesson["id"], "answers": answers, "first": first}
    path = "/api/rescue/complete"
    for patch, status in (({"answers": first}, 400), ({"first": [3]*4}, 400),
                          ({"answers": answers[:2]}, 422), ({"lesson_id": "expired"}, 409)):
        assert client.post(path, headers=student, json={**body, **patch}).status_code == status
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(path, headers=student, json=body), range(2)))
    assert all(resp.status_code == 200 for resp in results)
    assert sorted(resp.json()["xp"] for resp in results) == [0, 8]
    assert client.post("/api/shield", headers=student).status_code == 400
    with db.SessionLocal() as session:
        user = session.scalar(select(User).where(User.telegram_id == 911338))
        assert user.xp == 8 and user.coins == 40 and user.streak == 5
        assert len(session.scalars(select(XpEvent).filter_by(user_id=user.id, reason="rescue")).all()) == 1
        mistake = session.scalars(select(Mistake).filter_by(user_id=user.id)).one()
        assert mistake.phrase == lesson["steps"][0]["options"][answers[0]]
        assert mistake.misses == 1 and mistake.translation == lesson["steps"][0]["prompt"]


def test_shield_confirms_day_and_price_before_spending_once(client, student):
    path = "/api/shield"
    shield = client.get(path, headers=student).json()["shield"]
    offer = {"day": shield["day"], "expected_cost": shield["cost"]}
    for patch in ({"day": "2026-12-13"}, {"expected_cost": 0}):
        assert client.post(path, headers=student, json={**offer, **patch}).status_code == 409
    assert client.get(path, headers=student).json()["shield"]["coins"] == 40
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(path, headers=student, json=offer), range(2)))
    assert sorted(resp.status_code for resp in results) == [200, 400]
    after = client.get(path, headers=student).json()["shield"]
    assert after["protected"] and not after["open"] and after["coins"] == 10
    assert client.post("/api/rescue/complete", headers=student).json()["xp"] == 0


@pytest.mark.parametrize("url", ["/api/rescue/complete", "/api/shield"])
def test_legacy_bodyless_post(client, student, url):
    response = client.post(url, headers=student)
    assert response.status_code == 200
    assert response.json()["user"]["streak"] == (5 if "rescue" in url else 4)
