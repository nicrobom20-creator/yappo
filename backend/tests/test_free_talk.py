"""Chat, call and one-upload speech share the same learner-led topic without provider traffic."""
import asyncio
import json

import pytest
from sqlalchemy import select

from app import db, llm
from app.config import get_settings
from app.content import LANGUAGES, scene_script, scenes_for
from app.models import UsageDay


@pytest.mark.parametrize("language, phrase", [
    ("en", "I like music."), ("de", "Ich mag Musik."), ("zh", "我喜欢音乐。"),
    ("it", "Mi piace la musica."), ("fr", "J’écoute de la musique."), ("es", "Me gusta la música."),
])
def test_local_topics_have_no_prescribed_answer(language, phrase):
    item, = (s for s in scenes_for(language) if s["id"] == "free")
    assert item == scene_script(language, "free")
    assert item["opening"] and item["translation"] and "beats" not in item
    first = llm.demo_reply(language, "free", [], phrase)
    assert first["study"] == {"front": first["reply"], "back": first["translation"]}
    assert first["reply"] != item["opening"] and "песню" in first["translation"]
    assert first["correction"] is None and "без ИИ" in first["hint_ru"]
    seen = [{"role": "user", "text": phrase}, {"role": "assistant", "text": first["reply"]}]
    starter = llm.demo_reply(language, "free", [], "")["hint_ru"]
    hint = llm.demo_reply(language, "free", seen, "")["hint_ru"]
    assert starter.endswith(" — Хочу поговорить о…") and hint.endswith(" — Я часто слушаю…")
    follow = llm.demo_reply(language, "free", seen, "...")
    assert follow["reply"] != first["reply"] and follow["correction"] is None
    changed = llm.demo_reply(language, "free", seen, "Давай про кино")
    assert "фильм" in changed["translation"]


@pytest.fixture
def offline(monkeypatch, client):
    async def forbidden(*args, **kwargs):
        pytest.fail("A real provider must not be used by this test")
    monkeypatch.setattr(llm, "_gemini", forbidden)
    monkeypatch.setattr(llm, "_openai", forbidden)
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    return settings


def start(client, age):
    token = client.post("/api/auth/demo", json={"device_id": "free-talk-user"}).json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC",
                consent_voice=True, age_band=age, consent_terms=True)
    assert client.post("/api/onboarding", json=data).is_success


def free_item(client):
    item, = (s for s in client.get("/api/scenes").json()["scenes"] if s["id"] == "free")
    return item


def test_local_flag_and_shared_caps_for_chat_call_and_recording(offline, client, monkeypatch):
    start(client, "teen")
    item = free_item(client)
    assert item["local_only"]
    opening = client.post("/api/call", json={"scene": "free"}).json()
    assert opening["reply"] == item["opening"] and opening["translation"] == item["translation"]
    assert opening["call_seconds"] == 0
    hint = client.post("/api/chat", json={"scene": "free", "hint_only": True}).json()
    assert hint["hint_ru"] and hint["usage"]["chat"] == 0
    chat = client.post("/api/chat", json={"scene": "free", "text": "Let's talk about music."}).json()
    assert chat["usage"]["chat"] == 1 and chat["source"] == "demo"
    context = {"scene": "free", "history": [{"role": "user", "text": "Let's talk about music."},
                                            {"role": "assistant", "text": chat["reply"]}]}
    call = client.post("/api/call", json={**context, "text": "Jazz!"}).json()
    assert call["reply"] != chat["reply"] and call["call_seconds"] == 12

    async def transcribe(*args):
        return "I enjoy travel."

    monkeypatch.setattr("app.main.transcribe", transcribe)
    record = client.post("/api/speech", files={"audio": ("mic.webm", b"a"*512, "audio/webm")},
                         data={"turn": json.dumps(context), "mode": "call", "lang": "en-US"})
    reply = record.json()["turn"]
    assert "посетить" in reply["translation"] and reply["call_seconds"] == 24
    assert "user" not in reply and reply["correction"] is None
    with db.SessionLocal() as session:
        today = session.scalar(select(UsageDay))
        today.chats, today.call_seconds = 5, 180
        session.commit()
    for path in ("/api/call", "/api/chat"):
        assert client.post(path, json={"scene": "free", "text": "Hello"}).status_code == 429


def test_live_conversation_preserves_context_but_never_forces_a_scene(offline, client, monkeypatch):
    start(client, "adult")
    assert "local_only" not in free_item(client)
    seen = []

    async def answer(settings, prompt, history, text):
        seen.append((prompt, history, text))
        return {"reply": "Which moon?", "translation": "Какая луна?", "hint_ru": "", "correction": None}

    monkeypatch.setattr(llm, "_openai", answer)
    history = [{"role":"user", "text":"a@example.net"}, {"role":"assistant", "text":"Let's discuss Saturn."}]
    body = {"scene": "free", "history": history, "text": "What about its moon?"}
    for path in ("/api/chat", "/api/call"):
        result = client.post(path, json=body).json()
        assert result["source"] == "llm" and result["reply"] == "Which moon?"
        assert not result["hint_ru"] and result["correction"] is None
        assert result.get("study") is None
    assert len(seen) == 2
    chat_prompt, call_prompt = (item[0] for item in seen)
    assert "Разговор по телефону" not in chat_prompt
    assert "Разговор по телефону" in call_prompt and len(call_prompt) < len(chat_prompt)
    assert all(field in call_prompt for field in ("translation", "correction", "hint_ru", "note_ru"))
    for prompt, prior, text in seen:
        assert "Тему выбирает ученик" in prompt and LANGUAGES["en"]["native"] in prompt
        assert all(part not in prompt for part in ("Опора сцены", "образец:", "Не выходи из сцены", "Saturn"))
        assert "a@example.net" not in str(prior) and prior[-1] == history[-1]
        assert text == body["text"]
    private = client.post("/api/chat", json={**body, "text": "a@example.net"}).json()
    assert private["source"] == "demo" and len(seen) == 2
    monkeypatch.setattr(offline, "llm_api_key", "")
    assert free_item(client)["local_only"]
    assert client.post("/api/chat", json=body).json()["source"] == "demo" and len(seen) == 2


def test_slow_provider_uses_labelled_practice_questions(offline, client, monkeypatch):
    start(client, "adult")

    async def timeout(*args):
        raise asyncio.TimeoutError()

    monkeypatch.setattr(llm, "_openai", timeout)
    result = client.post("/api/call", json={"scene":"free", "text":"I like games."}).json()
    assert result["source"] == "fallback" and "без ИИ" in result["hint_ru"]
    assert "игру" in result["translation"] and result["correction"] is None


@pytest.mark.parametrize("phrase, fragment", [
    ("How are you?", "Как у тебя"), ("I plan to study English", "научиться"),
    ("My pets", "животным"), ("Thanks", "Пожалуйста"), ("bye", "следующего раза"),
])
def test_local_practice_translates_every_prompt(phrase, fragment):
    for language in LANGUAGES:
        result = llm.demo_reply(language, "free", [], phrase)
        assert result["reply"] and fragment in result["translation"]
        assert result["study"]["front"] == result["reply"]


def test_local_preview_respects_restrictions_and_actual_provider(offline, monkeypatch):
    def local(age="adult", kids=False):
        return llm.local_conversation_only(offline, age_band=age, kids_mode=kids)
    assert local("teen") and local("under14") and local(None) and local(kids=True)
    assert not local()
    monkeypatch.setattr(offline, "llm_api_key", "")
    monkeypatch.setattr(offline, "gemini_api_key", "test-key")
    assert local()
    monkeypatch.setattr(offline, "llm_provider", "gemini")
    assert not local()
    assert local("teen")
