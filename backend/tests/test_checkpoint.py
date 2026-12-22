import json
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app import db
from app.checkpoints import questions_for
from app.content import LANGUAGES, get_node, ordered_nodes
from app.models import StudyCheck, User, Progress


def test_catalog_checkpoint_integrity():
    for lang in LANGUAGES:
        for level in ("start", "base", "talk"):
            user = User(language=lang, placement_level=level)
            for node in ordered_nodes(lang):
                questions = questions_for(get_node(node["id"]), user)
                assert questions, (lang, level, node["id"])
                for q in questions:
                    assert q["prompt"] and q["explanation"]
                    assert len(set(q["options"])) == len(q["options"]) >= 2
                    assert q["options"][q["key"]]


def _begin(client, node):
    response = client.post(f"/api/study/{node}/check")
    assert response.status_code == 200, response.text
    data = response.json()
    assert all(set(q) == {"prompt", "options"} for q in data["questions"])
    with db.SessionLocal() as session:
        row = session.scalar(select(StudyCheck).filter_by(token=data["token"]))
        key = [q["key"] for q in json.loads(row.questions)]
    return dict(token=data["token"], answers=key)


def test_checkpoint_retry_and_concurrent_completion(client):
    auth = client.post("/api/auth/demo", json={"device_id": "test-checkpoint"})
    client.headers["Authorization"] = "Bearer " + auth.json()["token"]
    assert client.post("/api/onboarding", json=dict(
        language="en", mascot="parrot", daily_goal=15, timezone="UTC")).is_success
    assert client.post("/api/study/en-1-build/check").status_code == 403
    story = _begin(client, "en-1-story")
    assert client.post("/api/stories/en-1-story/complete", json=story).is_success
    path = "/api/lessons/en-1-vocab/complete"
    assert client.post(path, json={"mistakes": 0, "combo": 20}).status_code == 422
    assert client.post(path, json=story).status_code == 409
    body = _begin(client, "en-1-vocab")
    answers = body["answers"].copy()
    answers[0] = int(not answers[0])
    retry = client.post(path, json={**body, "answers": answers})
    assert retry.status_code == 422
    assert retry.json()["detail"]["errors"][0]["explanation"]
    assert body == _begin(client, "en-1-vocab")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(path, json=body).json(), range(2)))
    assert sorted(result["replay"] for result in results) == [False, True]
    assert sum(result["xp_gained"] for result in results) == get_node("en-1-vocab")["xp"]
    assert all(result["user"]["usage"]["lessons"] == 1 for result in results)
    with db.SessionLocal() as session:
        assert session.scalar(select(Progress).filter_by(node_id="en-1-vocab")).mistakes == 1


def test_shuffle_tracks_original_identity_and_does_not_mutate_catalog(monkeypatch):
    from app.practice import shuffle_steps

    monkeypatch.setattr("app.practice.random.shuffle", lambda values: values.reverse())
    steps = [{"type": "choice", "options": ["a", "b", "a"], "answer": 0},
             {"type": "talk", "beats": [{"best": True}, {"best": False}]}]
    mixed = shuffle_steps(steps)
    assert mixed[0]["answer"] == 2
    assert mixed[1]["beats"][1]["best"]
    assert steps[0]["answer"] == 0 and steps[1]["beats"][0]["best"]


def test_complete_city_trips_and_earn_only_their_own_pins(client):
    from app.course_trips import TRIPS
    from app.content import chapters_for
    from datetime import datetime, timedelta, timezone
    for code, (city, name, *_) in TRIPS.items():
        client.headers.pop("Authorization", None)
        auth = client.post("/api/auth/demo", json={"device_id": "trip-" + city}).json()
        client.headers["Authorization"] = "Bearer " + auth["token"]
        assert client.post("/api/onboarding", json=dict(language=code, mascot="parrot", daily_goal=10,
            timezone="UTC", consent_terms=True, age_band="teen")).is_success
        with db.SessionLocal() as session:
            user = session.get(User, auth["user"]["id"])
            user.premium_until = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=1)
            session.commit()
        trip = next(c for c in chapters_for(code) if c.get("city") == city)
        for node in trip["nodes"]:
            base = "stories" if node["kind"] == "story" else "lessons"
            path = f"/api/{base}/{node['id']}"
            opened = client.get(path)
            assert opened.status_code == 200 and opened.json()["city"] == city
            assert opened.json()["city_name"] == name
            result = client.post(path + "/complete", json=_begin(client, node["id"]))
            assert result.is_success, result.text
        pins = [item["id"] for item in client.get("/api/shop").json()["items"]
                if item.get("souvenir") and item["owned"]]
        assert pins == ["pin-" + city]
        assert client.post("/api/shop/equip", json={"item_id": pins[0]}).json()["user"]["outfits"] == pins
