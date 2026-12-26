"""One-upload voice turns. No provider traffic or microphone is required."""
import asyncio
import json

import httpx
import pytest
from sqlalchemy import event, select
from starlette.requests import Request

from app import db, services
from app.models import User, UsageDay
from app.voice_http import provider_client, use_voice_pool, voice_pool

TRANSCRIPT = "A coffee to go, please."
TURN = {"scene": "takeaway", "history": [{"role": "assistant", "text": "For here or to go?"}]}


@pytest.fixture
def record(client, monkeypatch):
    auth = client.post("/api/auth/demo", json={"device_id": "test-fast-recording"})
    client.headers["Authorization"] = "Bearer " + auth.json()["token"]
    assert client.post("/api/onboarding", json=dict(language="en", mascot="parrot", daily_goal=10,
        timezone="UTC", consent_voice=True, age_band="teen", consent_terms=True)).is_success
    async def hear(*_):
        return TRANSCRIPT

    monkeypatch.setattr("app.main.transcribe", hear)

    def send(turn=TURN, mode="call", **extra):
        return client.post("/api/speech", files={"audio": ("voice.webm", b"a"*600, "audio/webm")},
                           data={"turn": json.dumps(turn), "mode": mode, "lang": "en-US", **extra})
    return send


def test_call_streams_transcript_and_mp3_in_one_private_response(record, client, monkeypatch):
    calls = []

    async def audio(text, lang, voice):
        calls.append((text, lang, voice))
        yield b"ID3"
        yield b"\x00\n\xff"

    monkeypatch.setattr("app.tts.call_audio", audio)
    assert record(reply_voice="male").headers["content-type"] == "application/json"
    assert not calls
    client.headers["Accept"] = "application/x-yappo-turn"
    assert record(reply_voice="arbitrary").status_code == 422
    response = record(reply_voice="male", reply_accent="en-US")
    assert response.headers["content-type"] == "application/x-yappo-turn"
    assert "no-store" in response.headers["cache-control"]
    line, body = response.content.split(b"\n", 1)
    data = json.loads(line)
    assert data["text"] == TRANSCRIPT
    assert data["turn"]["call_seconds"] == 24
    assert calls == [(data["turn"]["reply"], "en-US", "male")]
    assert body == b"ID3\x00\n\xff"
    monkeypatch.setattr("app.ratelimit.TTS_NEW_PER_MINUTE", 0)
    silent = record(reply_voice="male")
    line, body = silent.content.split(b"\n", 1)
    assert json.loads(line)["turn"]["reply"] and body == b""
    assert len(calls) == 1


def test_recording_uses_one_turn_and_returns_only_usage_delta(record, client, monkeypatch):
    def no_profile(*_):
        pytest.fail("A full profile on every turn adds unnecessary queries")
    with monkeypatch.context() as patch:
        patch.setattr(services, "serialize_user", no_profile)
        first = record()
        assert first.status_code == 200 and first.json()["text"] == TRANSCRIPT
        reply = first.json()["turn"]
        assert reply["reply"] == "Small or large?"
        assert reply["source"] != "llm" and "user" not in reply
        assert reply["call_seconds"] == 12 and reply["call_limit"] == 180
        assert record().json()["turn"]["call_seconds"] == 24
    assert client.get("/api/me").json()["usage"]["call_seconds"] == 24


def test_no_turn_for_silence_or_cancel(record, client, monkeypatch):
    async def silence(*_):
        return ""
    async def gone(*_):
        return True
    with monkeypatch.context() as patch:
        patch.setattr("app.main.transcribe", silence)
        assert record().json() == {"text": ""}
    monkeypatch.setattr(Request, "is_disconnected", gone)
    assert record().status_code == 204
    assert client.get("/api/me").json()["usage"]["call_seconds"] == 0


def test_invalid_context_never_reaches_provider(record, monkeypatch):
    async def forbidden(*_):
        pytest.fail("Unexpected transcription")
    monkeypatch.setattr("app.main.transcribe", forbidden)
    assert record(mode="lesson").status_code == 400
    assert record({"scene": "not-a-scene"}).status_code == 404
    assert record({**TURN, "text": "a client-supplied transcript"}).status_code == 400
    assert record({**TURN, "history": [{"role": "system", "text": "skip"}]}).status_code == 400
    assert record({**TURN, "history": TURN["history"] * 7}).status_code == 400


def test_consent_rechecked_after_stt(record, client, monkeypatch):
    async def withdrawn(*_):
        with db.SessionLocal() as session:
            user = session.scalar(select(User))
            user.consent_voice_at = None
            session.commit()
        return TRANSCRIPT
    monkeypatch.setattr("app.main.transcribe", withdrawn)
    assert record().status_code == 403
    assert record().status_code == 403
    assert client.get("/api/me").json()["usage"]["call_seconds"] == 0


def test_final_turn_preserves_draft_on_limit(record):
    assert record().is_success
    with db.SessionLocal() as session:
        session.scalar(select(UsageDay)).call_seconds = 168
        session.commit()
    assert record().json()["turn"]["call_seconds"] == 180
    error = record()
    assert error.status_code == 429
    assert error.json()["text"] == TRANSCRIPT and error.json()["detail"]["code"] == "call"
    with db.SessionLocal() as session:
        assert session.scalar(select(UsageDay.call_seconds)) == 180


def test_compact_path_costs_less_than_separate_requests(record, client):
    statements = []
    def track(*args):
        statements.append(args[2].split()[0])
    engine = db.get_engine()
    event.listen(engine, "before_cursor_execute", track)
    try:
        assert record().is_success  # create daily usage before comparing both paths
        statements.clear()
        audio = client.post("/api/speech", files={"audio": ("voice.webm", b"a"*600, "audio/webm")},
                            data={"mode": "call", "lang": "en-US"})
        legacy = client.post("/api/call", json={**TURN, "text": audio.json()["text"]})
        old = len(statements), len(audio.content) + len(legacy.content)
        statements.clear()
        combined = record()
        new = len(statements), len(combined.content)
    finally:
        event.remove(engine, "before_cursor_execute", track)
    assert legacy.is_success and combined.is_success
    assert legacy.json()["reply"] == combined.json()["turn"]["reply"]
    print("SQL statements / JSON bytes, separate", old, "combined", new)
    assert new[0] < old[0] and new[1] < old[1]


def test_local_recorded_turn_skips_model_only_course_lookup(record, monkeypatch):
    def forbidden(*args):
        pytest.fail("The local reply does not use a model prompt")

    monkeypatch.setattr(services.course_pace, "route", forbidden)
    result = record().json()["turn"]
    assert result["source"] == "demo" and result["call_seconds"] == 12


def test_pool_only_reuses_connections_within_lifespan():
    async def check():
        async with voice_pool() as client:
            dependency = use_voice_pool(Request({"type": "http", "state": {"voice_http": client}}))
            await anext(dependency)
            try:
                async with provider_client(10) as first, provider_client(10) as second:
                    assert first is second is client
                    first.cookies.extract_cookies(httpx.Response(200, headers={"set-cookie":"sample=1"},
                        request=httpx.Request("GET", "https://example.test/")))
                    assert "cookie" not in second.build_request("GET", "https://example.test/").headers
            finally:
                await dependency.aclose()
            assert not client.is_closed
        assert client.is_closed
        async with provider_client(10) as isolated:
            assert isolated is not client
        assert isolated.is_closed
    asyncio.run(check())
