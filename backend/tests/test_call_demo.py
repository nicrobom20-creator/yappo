import asyncio

import pytest

from sqlalchemy import select

from app.models import UsageDay
from app.phrase_bank import BANK
from app.services import ServiceError, get_or_create_user, voice_turn


def test_lesson_lines_are_real_phrases():
    for language, rows in BANK.items():
        assert len(rows) >= 20, language
        seen = set()
        for row in rows:
            assert " — " not in row["say"], row["say"]
            assert row["say"] not in seen, row["say"]
            seen.add(row["say"])
            assert row["ru"]


def _learner(session, telegram_id=880):
    user, _ = get_or_create_user(session, telegram_id, "call", "Аня", "")
    user.language = "en"
    user.mascot = "parrot"
    user.onboarded = True
    session.commit()
    return user


def test_voice_turn_answers_without_a_model_and_counts_seconds(session):
    user = _learner(session)
    first = asyncio.run(voice_turn(session, user, scene="cafe", text="", history=[]))
    assert first["reply"]
    assert first["call_seconds"] == 0
    assert first["call_limit"] == 180
    spoken = asyncio.run(voice_turn(session, user, scene="cafe", text="A tea, please", history=[]))
    assert spoken["reply"]
    assert spoken["call_seconds"] == 12
    again = asyncio.run(voice_turn(session, user, scene="cafe", text="No, thank you", history=[{"role": "user", "text": "A tea, please"}]))
    assert again["call_seconds"] == 24


def test_voice_turn_stops_when_free_minutes_are_gone(session):
    user = _learner(session, 881)
    asyncio.run(voice_turn(session, user, scene="cafe", text="", history=[]))
    row = session.scalar(select(UsageDay).where(UsageDay.user_id == user.id))
    assert row is not None
    row.call_seconds = 180
    session.commit()
    with pytest.raises(ServiceError) as caught:
        asyncio.run(voice_turn(session, user, scene="cafe", text="Hello", history=[]))
    assert caught.value.status == 429


def test_call_preserves_scene_when_reply_times_out(session, monkeypatch):
    async def stalled(*args, **kwargs):
        await asyncio.sleep(10)
        raise AssertionError("Should have timed out")

    monkeypatch.setattr("app.services.chat_reply", stalled)
    user = _learner(session, 882)
    result = asyncio.run(voice_turn(session, user, scene="practice-gate", text="Where is gate five?", history=[]))
    assert result["source"] != "llm" and result["reply"]
    assert result["call_seconds"] == 12


def test_speech_accepts_both_modes_and_reports_timeouts(client, monkeypatch):
    calls = []

    async def transcribe(data, filename, mime, lang):
        calls.append((len(data), mime, lang))
        if len(calls) == 3:
            raise asyncio.TimeoutError()
        return "A ticket, please."

    monkeypatch.setattr("app.main.transcribe", transcribe)
    auth = client.post("/api/auth/demo", json={"device_id":"test-call-mode"})
    client.headers["Authorization"] = "Bearer " + auth.json()["token"]
    assert client.post("/api/onboarding", json=dict(language="en", mascot="parrot", daily_goal=10,
        timezone="UTC", consent_voice=True, age_band="teen", consent_terms=True)).is_success
    files = {"audio": ("voice.webm", b"v"*400, "audio/webm")}
    for mode in ({}, {"mode":"call"}):
        r = client.post("/api/speech", files=files, data={"lang":"en-US", **mode})
        assert r.json()["text"] == "A ticket, please."
    r = client.post("/api/speech", files=files, data={"lang":"en-US", "mode":"call"})
    assert r.status_code == 504
    assert calls == [(400, "audio/webm", "en-US")]*3
    for data in ({}, {"lang": "not-a-language"}):
        assert client.post("/api/speech", files=files, data=data).is_success
        assert calls[-1] == (400, "audio/webm", "en")
    assert client.get("/api/me").json()["usage"]["call_seconds"] == 0


@pytest.mark.parametrize("level, answer", [
    ("start", "A coffee to go, please."),
    ("base", "Just the bill, please."),
    ("confident", "Exactly what I needed!"),
])
def test_london_choice_follows_band_and_shuffle(session, monkeypatch, level, answer):
    from app.services import story_payload
    user = _learner(session)
    user.english_level = level
    for reverse in [False, True]:
        monkeypatch.setattr("app.services.random.shuffle", lambda rows: rows.reverse() if reverse else None)
        scene = story_payload(session, user, "en-1-story")
        exercise = scene["practice"]
        assert exercise["phrase"] == scene["lines"][1]["text"]
        assert len({opt["text"] for opt in exercise["options"]}) == 2
        assert exercise["options"][int(reverse)] == {"id": exercise["answer"], "text": answer}
        assert user.xp == 0


def test_takeaway_roleplay():
    from app.llm import demo_reply
    result = demo_reply("en", "takeaway", [], "To go, please.")
    assert result["reply"] == "Small or large?"
    assert result["correction"] is None
