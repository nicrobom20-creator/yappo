import asyncio

import httpx

from app.config import Settings
from app.llm import chat_reply


class _Response:
    def __init__(self, payload, status=200):
        self.status_code = status
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=None, response=None)

    def json(self):
        return self._payload


class _Client:
    url = ""
    payload = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def post(self, url, json=None, headers=None):
        _Client.url = url
        _Client.payload = json
        _Client.headers = headers
        return _Response({
            "candidates": [{
                "content": {"parts": [{"text": '{"reply":"Hello!","correction":null,"hint_ru":"Скажи hello."}'}]},
            }],
        })


def test_gemini_uses_flash_and_companion_persona(monkeypatch):
    monkeypatch.setattr(httpx, "AsyncClient", _Client)
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="test-key",
        gemini_model="gemini-3.1-flash-lite",
        llm_api_key="",
    )
    result = asyncio.run(chat_reply(
        settings,
        language="en",
        scene_id="cafe",
        history=[],
        user_text="Hello",
        mascot_name="Рыжик",
        mascot_id="fox",
    ))
    assert result["source"] == "llm"
    assert result["reply"] == "Hello!"
    assert result["hint_ru"] == "Скажи hello."
    assert "gemini-3.1-flash-lite:generateContent" in _Client.url
    assert "Рыжик" in _Client.payload["systemInstruction"]["parts"][0]["text"]
    assert _Client.headers["x-goog-api-key"] == "test-key"


def test_gemini_http_error_falls_back_to_demo(monkeypatch):
    class _Down(_Client):
        async def post(self, url, json=None, headers=None):
            raise httpx.ConnectError("gemini down")

    monkeypatch.setattr(httpx, "AsyncClient", _Down)
    settings = Settings(llm_provider="gemini", gemini_api_key="test-key", llm_api_key="")
    result = asyncio.run(chat_reply(
        settings,
        language="en",
        scene_id="cafe",
        history=[],
        user_text="Hello",
        mascot_name="Яппо",
        mascot_id="parrot",
    ))
    assert result["source"] == "fallback"
    assert result["reply"]


def test_call_keeps_private_thoughts_out_of_spoken_reply(monkeypatch):
    class Mixed(_Client):
        async def post(self, url, json=None, headers=None):
            prompt = json["systemInstruction"]["parts"][0]["text"]
            assert "Разговор по телефону" in prompt and "Оставайся в роли" in prompt
            assert "средний" in prompt and "безопасные для детей темы" in prompt
            return _Response({"candidates": [{"content": {"parts": [
                {"thought": True, "text": '{"reply":"wrong line"}'},
                {"text": '{"reply":"Tea it is!",'},
                {"text": '"translation":"Тогда чай!","correction":null,"hint_ru":"Ответь."}'},
            ]}}]})

    monkeypatch.setattr(httpx, "AsyncClient", Mixed)
    settings = Settings(llm_provider="gemini", gemini_api_key="test-key")
    result = asyncio.run(chat_reply(settings, language="en", scene_id="cafe",
                                    history=[], user_text="Tea, please.", mascot_name="Яппо",
                                    band="mid", spoken=True))
    assert result["source"] == "llm" and result["reply"] == "Tea it is!"
    assert result["translation"] == "Тогда чай!" and result["hint_ru"] == "Ответь."


def test_call_does_not_repeat_unrelated_provider_rejections(monkeypatch):
    calls = []

    class Rejected(_Client):
        async def post(self, url, json=None, headers=None):
            calls.append(url)
            return _Response({"error": {"message": "invalid model"}}, status=400)

    monkeypatch.setattr(httpx, "AsyncClient", Rejected)
    for provider in ("gemini", "openai"):
        settings = Settings(llm_provider=provider, gemini_api_key="test-key", llm_api_key="test-key")
        result = asyncio.run(chat_reply(settings, language="en", scene_id="free",
                                        history=[], user_text="Hello", mascot_name="Яппо", spoken=True))
        assert result["source"] == "fallback"
    assert len(calls) == 2


def test_call_keeps_fallback_for_chat_service_without_json_format(monkeypatch):
    calls = []

    class Legacy(_Client):
        async def post(self, url, json=None, headers=None):
            calls.append("response_format" in json)
            if "response_format" in json:
                return _Response({"error": {"param": "response_format"}}, status=400)
            return _Response({"choices": [{"message": {"content": '{"reply":"Hi!"}'}}]})

    monkeypatch.setattr(httpx, "AsyncClient", Legacy)
    result = asyncio.run(chat_reply(Settings(llm_provider="openai", llm_api_key="test-key"),
                                    language="en", scene_id="free", history=[], user_text="Hello",
                                    mascot_name="Яппо", spoken=True))
    assert calls == [True, False]
    assert result["source"] == "llm" and result["reply"] == "Hi!"


def test_private_input_stays_local_and_history_is_scrubbed(monkeypatch):
    monkeypatch.setattr(httpx, "AsyncClient", _Client)
    settings = Settings(llm_provider="gemini", gemini_api_key="test-key")
    args = dict(language="en", scene_id="cafe", mascot_name="Яппо",
                history=[{"role": "user", "text": "test@example.org"}])
    _Client.payload = None
    for extra in (dict(user_text="Hello", local_only=True), dict(user_text="4111 1111 1111 1111")):
        assert asyncio.run(chat_reply(settings, **args, **extra))["source"] == "demo"
        assert _Client.payload is None
    asyncio.run(chat_reply(settings, **args, user_text="Hello", band="mid"))
    assert "test@example.org" not in str(_Client.payload)
    assert "средний" in str(_Client.payload)
    assert _Client.payload["generationConfig"]["maxOutputTokens"] == 512


def test_coach_focus_uses_only_trusted_course_context(monkeypatch):
    from app.llm import demo_reply
    from app.content import scene_script
    script = scene_script("it", "practice-gate")
    first = script["beats"][0]
    wrong = [{"role": "user", "text": "Scusi?"}]
    result = demo_reply("it", "practice-gate", wrong, first["model"], "words")
    assert result["correction"] is None
    assert result["reply"] == first["ok"]
    assert first["model"] in result["hint_ru"]
    monkeypatch.setattr(httpx, "AsyncClient", _Client)
    settings = Settings(llm_provider="gemini", gemini_api_key="test-key")
    asyncio.run(chat_reply(settings, language="it", scene_id="cafe", history=[],
                          user_text="Salve", mascot_name="Яппо", focus="writing", weak_skill="build"))
    prompt = _Client.payload["systemInstruction"]["parts"][0]["text"]
    assert "пунктуацию" in prompt and "build" in prompt
