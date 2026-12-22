def _auth(client):
    created = client.post("/api/auth/demo", json={"device_id": "night-fixes-device"})
    assert created.status_code == 200, created.text
    token = created.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    onboard = client.post(
        "/api/onboarding",
        headers=headers,
        json={
            "language": "en",
            "mascot": "parrot",
            "daily_goal": 15,
            "reminder_time": "19:00",
            "timezone": "Europe/Moscow",
            "english_level": "start",
            "study_goal": "fun",
            "languages": ["en"],
            "placement_level": "start",
            "age_band": "adult",
            "consent_terms": True,
            "consent_voice": True,
            "reminders": False,
        },
    )
    assert onboard.status_code == 200, onboard.text
    return headers


def test_pet_home_returns_nested_pet(client):
    headers = _auth(client)
    body = client.get("/api/pet", headers=headers).json()
    assert "pet" in body
    assert body["pet"]["code"]
    assert body["user"]["id"]
    fed = client.post("/api/pet/feed", headers=headers)
    assert fed.status_code in {200, 400}


def test_correct_mistake_is_graded_not_recorded(client):
    headers = _auth(client)
    missed = client.post(
        "/api/mistakes",
        headers=headers,
        json={"phrase": "A tea, please.", "translation": "Чай, пожалуйста.", "ok": False},
    )
    assert missed.status_code == 200
    tray = client.get("/api/mistakes", headers=headers).json()["items"]
    assert any(item["phrase"] == "A tea, please." for item in tray)

    remembered = client.post(
        "/api/mistakes/grade",
        headers=headers,
        json={"phrase": "A tea, please.", "translation": "Чай, пожалуйста.", "ok": True},
    )
    assert remembered.status_code == 200
    after = client.get("/api/mistakes", headers=headers).json()["items"]
    assert all(item["phrase"] != "A tea, please." for item in after)

    fresh = client.post(
        "/api/mistakes",
        headers=headers,
        json={"phrase": "Hello there.", "translation": "Привет.", "ok": True},
    )
    assert fresh.status_code == 200
    empty = client.get("/api/mistakes", headers=headers).json()["items"]
    assert all(item["phrase"] != "Hello there." for item in empty)


def test_missing_lesson_is_not_found(client):
    headers = _auth(client)
    missing = client.get("/api/lessons/does-not-exist", headers=headers)
    assert missing.status_code == 404
    assert "не найден" in missing.json()["detail"].lower()
