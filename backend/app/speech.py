"""Server speech-to-text. Never invents a transcript when no key is configured.

Whisper is used when STT_API_KEY is set. Otherwise a Gemini key transcribes
inline audio through generateContent, which is what iPhone Telegram can send.
"""

import asyncio
import base64
import json
import logging

import httpx

from app.voice_http import provider_client

from app.config import get_settings
from app.services import ServiceError

log = logging.getLogger("yappo.speech")

# Gemini answers 503 "high demand" and 429 in bursts. These are worth another try.
_RETRY_STATUS = {429, 500, 502, 503, 504}
_ATTEMPT_TIMEOUT = 25

_GEMINI_MIMES = {
    "audio/aac",
    "audio/flac",
    "audio/mp3",
    "audio/m4a",
    "audio/mpeg",
    "audio/mpga",
    "audio/mp4",
    "audio/opus",
    "audio/wav",
    "audio/webm",
}


def audio_mime(content_type: str, filename: str = "") -> str:
    raw = (content_type or "").split(";", 1)[0].strip().lower()
    if raw in _GEMINI_MIMES:
        return raw
    name = (filename or "").lower()
    if name.endswith(".mp4") or name.endswith(".m4a"):
        return "audio/mp4"
    if name.endswith(".aac"):
        return "audio/aac"
    if name.endswith(".wav"):
        return "audio/wav"
    if name.endswith(".mp3"):
        return "audio/mp3"
    return "audio/webm"


_SPEECH_LANG = {
    "en": "English",
    "fr": "French",
    "es": "Spanish",
    "de": "German",
    "zh": "Mandarin Chinese",
    "it": "Italian",
    "cmn": "Mandarin Chinese",
    "ru": "Russian",
}


def speech_language(lang: str) -> str:
    """ISO-639-1 code Whisper accepts, or empty when the client did not send one."""
    raw = (lang or "").strip().lower().replace("_", "-")
    if not raw:
        return ""
    prefix = raw.split("-", 1)[0]
    if prefix == "cmn":
        prefix = "zh"
    if prefix in {"en", "fr", "es", "de", "zh", "it", "ru"}:
        return prefix
    return ""


def transcript_instruction(lang: str) -> str:
    name = _SPEECH_LANG.get(speech_language(lang), "")
    spoken = f"The learner speaks {name}." if name else "The learner speaks a foreign language."
    script = " Write Chinese in simplified characters." if name == "Mandarin Chinese" else ""
    return (
        "You are a speech-to-text engine inside a language-learning app. "
        f"{spoken} Transcribe verbatim exactly what the learner said, word for word, "
        "even if it is mispronounced or ungrammatical. Never correct, complete, translate or guess."
        f"{script} If there is no clear human speech in the audio (silence, breathing, "
        "background noise, music), set speech to false and text to an empty string. Do not invent words."
    )


_TRANSCRIPT_SCHEMA = {
    "type": "OBJECT",
    "properties": {"speech": {"type": "BOOLEAN"}, "text": {"type": "STRING"}},
    "required": ["speech", "text"],
}


def gemini_audio_payload(data: bytes, content_type: str, filename: str = "", lang: str = "") -> dict:
    """Request body for models.generateContent with inline audio.

    Matches the Gemini REST shape: contents[].parts[].inlineData { mimeType, data }
    where data is standard base64. audio/mp4 and audio/webm are accepted MIME types.
    """
    mime = audio_mime(content_type, filename)
    return {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": transcript_instruction(lang)},
                    {
                        "inlineData": {
                            "mimeType": mime,
                            "data": base64.b64encode(data).decode("ascii"),
                        }
                    },
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 400,
            "responseMimeType": "application/json",
            "responseSchema": _TRANSCRIPT_SCHEMA,
        },
    }


def _gemini_text(payload: dict) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        return ""
    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    raw = "".join(str(part.get("text") or "") for part in parts).strip()
    return clean_transcript(raw)


def clean_transcript(raw: str) -> str:
    """Take the text from the JSON answer. Silence and noise give an empty string."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if isinstance(data, dict):
        if data.get("speech") is False:
            return ""
        raw = str(data.get("text") or "").strip()
    text = raw.strip().strip('"').strip()
    # models sometimes write a marker such as <noise> or [silence] instead of nothing
    if text[:1] in "<[(" and text[-1:] in ">])":
        return ""
    return text


async def _whisper(data: bytes, filename: str, content_type: str, key: str, lang: str = "") -> str:
    settings = get_settings()
    url = (settings.stt_base_url or "https://api.openai.com/v1").rstrip("/") + "/audio/transcriptions"
    form = {"model": settings.stt_model or "whisper-1"}
    code = speech_language(lang)
    if code:
        form["language"] = code
    try:
        async with provider_client(timeout=30) as client:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {key}"},
                data=form,
                files={"file": (filename or "phrase.webm", data, content_type or "application/octet-stream")},
            )
    except httpx.HTTPError as error:
        raise ServiceError(502, "Сервис распознавания не ответил. Попробуй ещё раз.") from error
    if response.status_code >= 400:
        raise ServiceError(502, "Сервис распознавания отклонил запись. Попробуй ещё раз.")
    try:
        return str((response.json() or {}).get("text") or "").strip()
    except ValueError:
        return ""


def _models() -> list[str]:
    settings = get_settings()
    main = (settings.gemini_model or "gemini-3.1-flash-lite").strip()
    chain = [main]
    for name in (settings.gemini_stt_fallback or "").split(","):
        name = name.strip()
        if name and name not in chain:
            chain.append(name)
    return chain


async def _gemini_once(model: str, body: dict, key: str) -> tuple[int, dict | None]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        async with provider_client(timeout=_ATTEMPT_TIMEOUT) as client:
            response = await client.post(
                url,
                json=body,
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
            )
    except httpx.HTTPError as error:
        log.warning("gemini stt %s: network error %s", model, type(error).__name__)
        return 0, None
    if response.status_code >= 400:
        detail = ""
        try:
            detail = str((response.json().get("error") or {}).get("status") or "")
        except (ValueError, AttributeError):
            pass
        log.warning("gemini stt %s: http %s %s", model, response.status_code, detail)
        return response.status_code, None
    try:
        return 200, response.json()
    except ValueError:
        log.warning("gemini stt %s: answer is not json", model)
        return 502, None


async def _gemini(data: bytes, filename: str, content_type: str, key: str, lang: str = "") -> str:
    body = gemini_audio_payload(data, content_type, filename, lang)
    # Main model twice, then the fallback models once each. A permanent client error skips the retry.
    plan = []
    for index, model in enumerate(_models()):
        plan.append(model)
        if index == 0:
            plan.append(model)
    for attempt, model in enumerate(plan):
        status, payload = await _gemini_once(model, body, key)
        if payload is not None:
            return _gemini_text(payload)
        if status not in _RETRY_STATUS and status != 0 and status != 404:
            break
        if attempt + 1 < len(plan):
            await asyncio.sleep(0.6)
    raise ServiceError(502, "Распознавание сейчас перегружено. Скажи ещё раз через пару секунд.")


async def transcribe(data: bytes, filename: str, content_type: str, lang: str = "") -> str:
    settings = get_settings()
    stt_key = (settings.stt_api_key or "").strip()
    if stt_key:
        return await _whisper(data, filename, content_type, stt_key, lang)
    gemini_key = (settings.gemini_api_key or "").strip()
    if gemini_key:
        return await _gemini(data, filename, content_type, gemini_key, lang)
    openai_key = (settings.llm_api_key or "").strip() if settings.llm_provider == "openai" else ""
    if openai_key:
        return await _whisper(data, filename, content_type, openai_key, lang)
    raise ServiceError(
        503,
        "Распознавание речи сейчас недоступно. Можно ответить текстом.",
    )
