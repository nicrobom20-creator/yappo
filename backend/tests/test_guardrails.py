"""Rate limits, one Telegram trial, opaque boards, and closed API docs."""

from pathlib import Path

from app.config import get_settings
from app.models import TrialGrant, User
from app.ratelimit import client_ip
from app.security import sign_session


def test_client_ip_prefers_the_real_client_not_the_proxy():
    class Host:
        host = "10.0.0.1"

    class Request:
        def __init__(self, headers):
            self.headers = headers
            self.client = Host()

    assert client_ip(Request({"true-client-ip": "9.9.9.9", "cf-connecting-ip": "8.8.8.8", "x-forwarded-for": "1.1.1.1, 5.5.5.5"})) == "9.9.9.9"
    assert client_ip(Request({"cf-connecting-ip": "8.8.8.8", "x-forwarded-for": "1.1.1.1, 5.5.5.5"})) == "8.8.8.8"
    assert client_ip(Request({"x-forwarded-for": "1.2.3.4, 5.6.7.8"})) == "1.2.3.4"
    assert client_ip(Request({})) == "10.0.0.1"


def test_register_demo_and_login_are_limited(client, monkeypatch):
    import app.ratelimit as limits

    monkeypatch.setattr(limits, "REGISTER_PER_HOUR", 1)
    monkeypatch.setattr(limits, "DEMO_PER_MINUTE", 1)
    monkeypatch.setattr(limits, "LOGIN_FAILS_BEFORE_LOCK", 3)

    first = client.post(
        "/api/auth/register",
        json={"email": "one@example.com", "password": "secretpass", "name": "Один"},
        headers={"X-Forwarded-For": "9.9.9.9, 8.8.8.8"},
    )
    assert first.status_code == 200, first.text
    same_client = client.post(
        "/api/auth/register",
        json={"email": "two@example.com", "password": "secretpass", "name": "Два"},
        headers={"X-Forwarded-For": "9.9.9.9, 1.2.3.4"},
    )
    assert same_client.status_code == 429
    assert "регистрац" in same_client.json()["detail"].lower()
    other_client = client.post(
        "/api/auth/register",
        json={"email": "three@example.com", "password": "secretpass", "name": "Три"},
        headers={"X-Forwarded-For": "7.7.7.7, 8.8.8.8"},
    )
    assert other_client.status_code == 200, other_client.text

    demo = client.post("/api/auth/demo", json={"device_id": "browser-demo-1"})
    assert demo.status_code == 200, demo.text
    again = client.post("/api/auth/demo", json={"device_id": "browser-demo-2"})
    assert again.status_code == 429
    assert "демо" in again.json()["detail"].lower()

    headers = {"X-Forwarded-For": "4.4.4.4"}
    for _ in range(3):
        wrong = client.post(
            "/api/auth/login",
            json={"email": "one@example.com", "password": "wrong-pass"},
            headers=headers,
        )
    assert wrong.status_code == 429
    locked = client.post(
        "/api/auth/login",
        json={"email": "one@example.com", "password": "secretpass"},
        headers=headers,
    )
    assert locked.status_code == 429
    assert "вход" in locked.json()["detail"].lower()


def test_tts_caps_new_phrases_and_cache(client, monkeypatch, tmp_path):
    import app.ratelimit as limits

    monkeypatch.setenv("TTS_DIR", str(tmp_path))
    monkeypatch.setenv("TTS_CACHE_MAX_BYTES", "300")
    monkeypatch.setattr(limits, "TTS_NEW_PER_MINUTE", 2)

    async def fake_synth(text, voice, dest: Path):
        dest.write_bytes(b"ID3" + text.encode() + b"x" * 220)

    monkeypatch.setattr("app.tts.synthesize", fake_synth)
    first = client.get("/api/tts", params={"text": "one", "lang": "en"})
    second = client.get("/api/tts", params={"text": "two", "lang": "en"})
    third = client.get("/api/tts", params={"text": "three", "lang": "en"})
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert third.status_code == 429
    assert "Озвучк" in third.json()["detail"]
    cached = client.get("/api/tts", params={"text": "two", "lang": "en"})
    assert cached.status_code == 200
    files = list(tmp_path.glob("*.mp3"))
    assert len(files) == 1
    assert sum(path.stat().st_size for path in files) <= 300


def test_telegram_trial_is_once_even_if_the_flag_is_cleared(client):
    from app import db as database

    session = database.SessionLocal()
    user = User(
        telegram_id=555001,
        first_name="Аня",
        referral_code="tgtrial1",
        public_id="YP-TGTR1",
    )
    session.add(user)
    session.commit()
    user_id = user.id
    session.close()
    headers = {"Authorization": f"Bearer {sign_session(user_id, get_settings().app_secret)}"}
    first = client.post("/api/trial", headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["premium"] is True

    session = database.SessionLocal()
    row = session.get(User, user_id)
    row.trial_used = False
    row.premium_until = None
    session.commit()
    session.close()
    second = client.post("/api/trial", headers=headers)
    assert second.status_code == 409

    session = database.SessionLocal()
    session.delete(session.get(User, user_id))
    session.commit()
    assert session.get(TrialGrant, 555001) is not None
    again = User(telegram_id=555001, first_name="Аня", referral_code="tgtrial2", public_id="YP-TGTR2")
    session.add(again)
    session.commit()
    new_id = again.id
    session.close()
    headers = {"Authorization": f"Bearer {sign_session(new_id, get_settings().app_secret)}"}
    blocked = client.post("/api/trial", headers=headers)
    assert blocked.status_code == 409


def test_boards_use_public_ids(client):
    created = client.post(
        "/api/auth/register",
        json={"email": "board@example.com", "password": "secretpass", "name": "Доска"},
    )
    assert created.status_code == 200, created.text
    user = created.json()["user"]
    headers = {"Authorization": f"Bearer {created.json()['token']}"}
    board = client.get("/api/leaderboard", headers=headers, params={"scope": "all"})
    assert board.status_code == 200, board.text
    mine = next(entry for entry in board.json()["entries"] if entry["you"])
    assert mine["id"] == user["public_id"]
    assert mine["id"] != user["id"]
    league = client.get("/api/league", headers=headers)
    assert league.status_code == 200, league.text
    row = next(item for item in league.json()["board"] if item["you"])
    assert row["id"] == user["public_id"]
    assert not str(row["id"]).isdigit()


def test_docs_open_only_when_the_flag_is_on(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import db as database
    from app.main import create_app

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/docs.db")
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<main>Yappo</main>")
    monkeypatch.setenv("STATIC_DIR", str(static))
    monkeypatch.setenv("EXPOSE_DOCS", "true")
    get_settings.cache_clear()
    database.reset_engine()
    with TestClient(create_app()) as exposed:
        assert exposed.get("/docs").status_code == 200
        assert exposed.get("/openapi.json").status_code == 200
    monkeypatch.setenv("EXPOSE_DOCS", "false")
    get_settings.cache_clear()
    with TestClient(create_app()) as hidden:
        assert hidden.get("/chat").text == "<main>Yappo</main>"
        assert hidden.get("/docs").status_code == 404
        assert hidden.get("/redoc").status_code == 404
        assert hidden.get("/docs/oauth2-redirect").status_code == 404
        assert hidden.get("/openapi.json").status_code == 404
    get_settings.cache_clear()
