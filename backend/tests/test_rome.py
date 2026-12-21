def test_secret_cities_stay_locked_without_premium(client):
    created = client.post(
        "/api/auth/register",
        json={"email": "rome@example.com", "password": "secretpass", "name": "Рим"},
    )
    headers = {"Authorization": f"Bearer {created.json()['token']}"}
    secrets = {
        "en": ("en-4", "Рим", "rome", "en-4-vocab"),
        "es": ("es-6", "Барселона", "barcelona", "es-6-vocab"),
        "fr": ("fr-6", "Ницца", "nice", "fr-6-vocab"),
        "de": ("de-6", "Зальцбург", "salzburg", "de-6-vocab"),
        "zh": ("zh-6", "Ханчжоу", "hangzhou", "zh-6-vocab"),
    }
    for language, (chapter_id, title, city, lesson_id) in secrets.items():
        client.post("/api/onboarding", headers=headers, json={
            "language": language, "mascot": "parrot", "daily_goal": 10, "timezone": "Europe/Moscow",
        })
        path = client.get("/api/path", headers=headers)
        assert path.status_code == 200, path.text
        secret = path.json()["chapters"][-1]
        assert secret["id"] == chapter_id
        assert secret["title"] == title
        assert secret["city"] == city
        assert secret["city_name"] == title
        assert secret["premium"] is True
        assert secret["unlocked"] is False
        assert all(node["status"] == "locked" for node in secret["nodes"])
        closed = client.get(f"/api/lessons/{lesson_id}", headers=headers)
        assert closed.status_code == 403
        if language != "en":
            free = next(item for item in path.json()["chapters"] if item["id"] == f"{language}-4")
            assert free["premium"] is False
            assert free["city"]
