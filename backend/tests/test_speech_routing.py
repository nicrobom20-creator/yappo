"""Provider contract checks. These tests never upload audio or load real credentials."""

import asyncio
from contextlib import asynccontextmanager

import httpx
import pytest

from app import speech
from app.config import get_settings


@pytest.fixture
def settings(monkeypatch):
    for key in ("STT_API_KEY", "LLM_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    for key in ("STT_BASE_URL", "LLM_BASE_URL"):
        monkeypatch.setenv(key, "https://api.openai.com/v1")
    get_settings.cache_clear()
    try:
        yield get_settings()
    finally:
        get_settings.cache_clear()


@pytest.fixture
def provider(monkeypatch):
    calls = []
    responses = []

    def handle(request):
        calls.append(request)
        return responses.pop(0)

    @asynccontextmanager
    async def client(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as conn:
            yield conn

    monkeypatch.setattr(speech, "provider_client", client)
    return calls, responses


@pytest.mark.parametrize("data,mime", [
    (b"\x00\x00\x00\x18ftypM4A ", "audio/mp4"),
    (b"\x1aE\xdf\xa3", "audio/webm"),
    (b"OggS", "audio/ogg"),
    (b"RIFF1234WAVE", "audio/wav"),
    (b"fLaC", "audio/flac"),
])
def test_recorder_container_wins_over_webview_label(settings, provider, data, mime):
    settings.stt_api_key = "dedicated-test"
    settings.stt_model = "gpt-4o-transcribe"
    settings.gemini_api_key = "unused-test"
    calls, responses = provider
    responses.append(httpx.Response(200, json={"text": " Yes. "}))
    audio = data + b"x" * 250
    assert asyncio.run(speech.transcribe(audio, "private.aac", "audio/aac", "en-GB")) == "Yes."
    assert len(calls) == 1
    assert str(calls[0].url) == "https://api.openai.com/v1/audio/transcriptions"
    form = calls[0].content
    assert b"private" not in form and b"gpt-4o-transcribe" in form and form.count(audio) == 1
    assert b'name="language"\r\n\r\nen\r\n' in form
    assert f'filename="phrase.{mime.split("/")[1]}"'.encode() in form
    assert f"Content-Type: {mime}".encode() in form
    inline = speech.gemini_audio_payload(audio, "audio/aac")["contents"][0]["parts"][1]["inlineData"]
    assert inline["mimeType"] == mime


def test_alternate_endpoint_needs_its_own_key(settings, provider):
    settings.llm_api_key = "chat-test"
    settings.stt_base_url = "https://test-provider.example/v1/"
    calls, responses = provider
    with pytest.raises(speech.ServiceError) as error:
        asyncio.run(speech.transcribe(b"data", "voice.wav", "audio/wav"))
    assert error.value.status == 503
    assert not calls
    settings.stt_api_key = "dedicated-test"
    responses.append(httpx.Response(200, json={"text": "Da."}))
    assert asyncio.run(speech.transcribe(b"data", "voice.wav", "audio/wav")) == "Da."
    assert len(calls) == 1
    assert calls[0].headers["Authorization"] == "Bearer dedicated-test"
    assert str(calls[0].url) == "https://test-provider.example/v1/audio/transcriptions"


@pytest.mark.parametrize("answer", ["[silence]", "<noise>", "(breathing)", ""])
def test_silence_is_not_a_learner_turn(settings, provider, answer):
    settings.stt_api_key = "dedicated-test"
    calls, responses = provider
    responses.append(httpx.Response(200, json={"text": answer}))
    assert asyncio.run(speech.transcribe(b"quiet", "voice.m4a", "audio/x-m4a")) == ""
    assert len(calls) == 1


@pytest.mark.parametrize("payload", [[], {"text": False}, {"text": ["hello"]}, {}])
def test_provider_errors_do_not_become_silence_or_speech(settings, provider, payload):
    settings.stt_api_key = "dedicated-test"
    settings.gemini_api_key = "unused-test"
    calls, responses = provider
    responses.append(httpx.Response(200, json=payload))
    with pytest.raises(speech.ServiceError) as error:
        asyncio.run(speech.transcribe(b"quiet", "voice.aac", "audio/aac"))
    assert error.value.status == 502 and len(calls) == 1


def test_gemini_discards_thinking_and_rejects_truncated_output():
    candidate = {"content": {"parts": [
        {"thought": True, "text": "model notes"},
        {"text": '{"speech":true,'},
        {"text": '"text":"Hi!"}'},
    ]}}
    assert speech._gemini_text({"candidates": [candidate]}) == "Hi!"
    candidate["finishReason"] = "MAX_TOKENS"
    with pytest.raises(speech.ServiceError) as error:
        speech._gemini_text({"candidates": [candidate]})
    assert error.value.status == 502
    with pytest.raises(speech.ServiceError):
        speech.clean_transcript('{"speech":true,"text":')


@pytest.mark.parametrize("status", [404, 429])
def test_unavailable_model_skips_unnecessary_resend(settings, provider, monkeypatch, status):
    settings.gemini_api_key = "gemini-test"
    settings.gemini_model = "removed-model"
    settings.gemini_stt_fallback = "working-model"
    calls, responses = provider
    responses.extend([
        httpx.Response(status),
        httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Hi!"}]}}]}),
    ])

    async def no_wait(_):
        pytest.fail("An unavailable model should not delay fallback")

    monkeypatch.setattr(speech.asyncio, "sleep", no_wait)
    assert asyncio.run(speech.transcribe(b"quiet", "x.webm", "audio/webm")) == "Hi!"
    assert len(calls) == 2 and "working-model" in calls[1].url.path


@pytest.mark.parametrize("failure", ["read", "malformed"])
def test_response_lost_after_upload_never_replays_audio(settings, monkeypatch, failure):
    settings.gemini_api_key = "gemini-test"
    settings.gemini_stt_fallback = "working-model"
    calls = []

    def handle(request):
        calls.append(request)
        if failure == "read":
            raise httpx.ReadError("connection lost")
        return httpx.Response(200, content=b"broken")

    @asynccontextmanager
    async def client(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as conn:
            yield conn

    monkeypatch.setattr(speech, "provider_client", client)
    with pytest.raises(speech.ServiceError) as error:
        asyncio.run(speech.transcribe(b"quiet", "x.webm", "audio/webm"))
    assert error.value.status == 502 and len(calls) == 1
