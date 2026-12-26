"""One feeding from two windows that both display the original balance."""
from concurrent.futures import ThreadPoolExecutor

from app import db
from app.models import User
from app.security import sign_session


def test_pet_balance_must_match_and_legacy_requests_still_work(client):
    with db.SessionLocal() as session:
        student = User(telegram_id=911528, first_name="Лена", language="de", timezone="UTC",
                       onboarded=True, referral_code="nest-aa", crackers=2, pet_full=20)
        session.add(student)
        session.commit()
        headers = {"Authorization":"Bearer " + sign_session(student.id, "test-secret")}

    def snapshot():
        return client.get("/api/pet", headers=headers).json()["pet"]

    endpoint = "/api/pet/feed"
    def feed(count):
        return client.post(endpoint, headers=headers, json={"expected_crackers": count})

    assert snapshot()["crackers"] == 2
    assert feed("2").status_code == 422
    assert feed(1).status_code == 409
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(feed, [2,2]))
    assert sorted(result.status_code for result in results) == [200,409]
    state = snapshot()
    assert state["crackers"] == 1 and state["full"] == 48
    assert client.post(endpoint, headers=headers).status_code == 200
    assert snapshot()["crackers"] == 0
    assert client.post(endpoint, headers=headers).status_code == 400
