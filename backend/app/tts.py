"""Neural speech for lesson words. Files are cached; the browser only speaks if the voice matches the language."""

import asyncio
import hashlib
import logging
import os
from pathlib import Path
from typing import Literal

logger = logging.getLogger("yappo.tts")

# Keep lessons slightly slower than conversations. Slow replay is controlled by the player.
LEARNER_RATE = "-5%"
DIALOGUE_RATE = "+0%"
VoiceProfile = Literal["female", "male"]

VOICES = {
    "en": "en-US-JennyNeural",
    "fr": "fr-FR-DeniseNeural",
    "es": "es-ES-ElviraNeural",
    "de": "de-DE-KatjaNeural",
    "zh": "zh-CN-XiaoxiaoNeural",
    "it": "it-IT-ElsaNeural",
    "ru": "ru-RU-SvetlanaNeural",
}


MALE_VOICES = {
    "en": "en-US-GuyNeural",
    "fr": "fr-FR-HenriNeural",
    "es": "es-ES-AlvaroNeural",
    "de": "de-DE-ConradNeural",
    "zh": "zh-CN-YunxiNeural",
    "it": "it-IT-DiegoNeural",
    "ru": "ru-RU-DmitryNeural",
}


def voice_for(lang: str, profile: VoiceProfile = "female") -> str:
    raw = (lang or "en").strip().lower().replace("_", "-")
    if raw == "en-gb":
        return "en-GB-RyanNeural" if profile == "male" else "en-GB-SoniaNeural"
    prefix = raw.split("-", 1)[0]
    if prefix == "cmn":
        prefix = "zh"
    choices = MALE_VOICES if profile == "male" else VOICES
    return choices.get(prefix, choices["en"])


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write"
        probe.write_bytes(b"ok")
        probe.unlink()
    except OSError:
        return False
    return True


def cache_dir() -> Path:
    raw = os.environ.get("TTS_DIR", "").strip()
    if raw:
        path = Path(raw)
        path.mkdir(parents=True, exist_ok=True)
        return path
    local = Path(__file__).resolve().parent.parent / "var" / "tts"
    for path in (Path("/data/tts"), Path("/tmp/yappo-tts"), local):
        if _writable(path):
            return path
    local.mkdir(parents=True, exist_ok=True)
    return local


def file_for(text: str, lang: str, profile: VoiceProfile = "female") -> Path:
    voice = voice_for(lang, profile)
    digest = hashlib.sha256(f"{voice}\n{LEARNER_RATE}\n{text.strip()}".encode()).hexdigest()[:24]
    return cache_dir() / f"{digest}.mp3"


async def synthesize(text: str, voice: str, dest: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=LEARNER_RATE)
    await communicate.save(str(dest))


_inflight: dict[str, asyncio.Task] = {}
_guard = asyncio.Lock()
_BACKOFF = (0.3, 0.8)


def _ready(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 200


def cache_max_bytes() -> int:
    raw = os.environ.get("TTS_CACHE_MAX_BYTES", "").strip()
    if raw.isdigit():
        return int(raw)
    return 64 * 1024 * 1024


def note_use(path: Path) -> None:
    try:
        os.utime(path, None)
    except OSError:
        return


def evict_cache(folder: Path | None = None, keep: Path | None = None) -> None:
    """Drop old files without evicting the one about to be served."""
    root = folder or cache_dir()
    limit = cache_max_bytes()
    files = [path for path in root.glob("*.mp3") if path.is_file()]
    total = 0
    sized: list[tuple[float, int, Path]] = []
    for path in files:
        try:
            stat = path.stat()
        except OSError:
            continue
        total += stat.st_size
        sized.append((stat.st_mtime, stat.st_size, path))
    if total <= limit:
        return
    sized.sort(key=lambda item: (item[0], 1 if keep is not None and item[2] == keep else 0))
    for _mtime, size, path in sized:
        if total <= limit:
            break
        if keep is not None and path == keep:
            continue
        path.unlink(missing_ok=True)
        total -= size


def audio_ready(text: str, lang: str, profile: VoiceProfile = "female") -> bool:
    clean = " ".join((text or "").split())
    if not clean:
        return False
    if len(clean) > 280:
        clean = clean[:280]
    return _ready(file_for(clean, lang, profile))


async def _build(path: Path, text: str, voice: str) -> Path:
    last: Exception | None = None
    temporary = path.with_suffix(".part")
    for attempt in range(3):
        try:
            await synthesize(text, voice, temporary)
            if _ready(temporary):
                temporary.replace(path)
                logger.info("tts cached voice=%s bytes=%s", voice, path.stat().st_size)
                return path
            temporary.unlink(missing_ok=True)
            last = RuntimeError("empty audio")
        except Exception as error:
            temporary.unlink(missing_ok=True)
            last = error
            logger.info("tts attempt %s failed voice=%s", attempt + 1, voice)
        if attempt < 2:
            await asyncio.sleep(_BACKOFF[attempt])
    raise last or RuntimeError("tts failed")


async def _cached_build(path: Path, text: str, voice: str) -> Path:
    try:
        # A long network stall must not keep an entry in the shared queue forever.
        ready = await asyncio.wait_for(_build(path, text, voice), timeout=12)
        note_use(ready)
        try:
            await asyncio.to_thread(evict_cache, ready.parent, keep=ready)
        except OSError:
            logger.warning("tts cache maintenance unavailable")
        return ready
    finally:
        path.with_suffix(".part").unlink(missing_ok=True)


def _finished(key: str, task: asyncio.Task) -> None:
    if _inflight.get(key) is task:
        _inflight.pop(key)
    if not task.cancelled():
        task.exception()  # All waiting clients might already have disconnected.


async def ensure_audio(text: str, lang: str, profile: VoiceProfile = "female") -> Path:
    clean = " ".join((text or "").split())
    if not clean:
        raise ValueError("empty")
    if len(clean) > 280:
        clean = clean[:280]
    path = file_for(clean, lang, profile)
    if _ready(path):
        note_use(path)
        return path
    key = str(path)
    async with _guard:
        if _ready(path):
            note_use(path)
            return path
        task = _inflight.get(key)
        if task is None:
            task = asyncio.create_task(_cached_build(path, clean, voice_for(lang, profile)))
            _inflight[key] = task
            task.add_done_callback(lambda finished: _finished(key, finished))
    # A user switching scenes must not cancel another learner's audio.
    return await asyncio.shield(task)


def dialogue_voice(lang: str, profile: VoiceProfile = "female") -> str:
    # Keep the lesson recordings stable. Dialogue previews use exactly the call voices.
    tag = lang.lower().replace("_", "-")
    if tag == "en-gb":
        return "en-GB-ThomasNeural" if profile == "male" else "en-GB-LibbyNeural"
    if tag in {"en", "en-us"}:
        return "en-US-AndrewMultilingualNeural" if profile == "male" else "en-US-AvaMultilingualNeural"
    return voice_for(lang, profile)


async def call_audio(text: str, lang: str, profile: VoiceProfile = "female"):
    """Private, non-persistent stream. No transcript in URLs, files or exception logs."""
    import edge_tts

    voice = edge_tts.Communicate(text, dialogue_voice(lang, profile), rate=DIALOGUE_RATE)
    try:
        async with asyncio.timeout(12):
            async for event in voice.stream():
                if event["type"] == "audio" and event["data"]:
                    yield event["data"]
    except Exception as error:
        # The response may already be playing. Do not retry partway through a sentence.
        logger.info("call audio unavailable: %s", type(error).__name__)
