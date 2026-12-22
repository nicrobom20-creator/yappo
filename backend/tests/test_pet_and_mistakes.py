import pytest


@pytest.fixture
def learner(client):
    auth = client.post("/api/auth/demo", json={"device_id": "pet-test-device"})
    client.headers["Authorization"] = f"Bearer {auth.json()['token']}"
    return client


def test_pet_screen_and_feeding_share_format(learner):
    from app import db
    from app.models import User

    with db.SessionLocal() as session:
        user = session.query(User).one()
        user.crackers = 1
        session.commit()

    home = learner.get("/api/pet").json()
    assert home["pet"]["crackers"] == home["crackers"] == 1
    assert home["pet"]["line"]
    assert home["pet"]["next_title"] == "Птенца"
    fed = learner.post("/api/pet/feed").json()
    assert fed["pet"].keys() == home["pet"].keys()
    assert fed["user"]["id"] == home["user"]["id"]
    assert fed["pet"]["crackers"] == 0
    assert learner.get("/api/pet").json()["pet"] == fed["pet"]
    assert learner.post("/api/pet/feed").status_code == 400


def test_correct_answers_do_not_create_or_increment_mistakes(learner):
    path = "/api/mistakes"
    card = {"phrase": "Good morning", "translation": "Доброе утро"}
    correct = {**card, "ok": True}
    assert learner.post(path, json=correct).is_success
    assert learner.get(path).json()["items"] == []
    assert learner.post(path, json={**card, "ok": False}).is_success
    assert learner.post(path, json=correct).is_success
    assert learner.get(path).json()["items"] == [{**card, "misses": 1}]
    assert learner.post(path + "/grade", json=correct).is_success
    assert learner.get(path).json()["items"] == []
