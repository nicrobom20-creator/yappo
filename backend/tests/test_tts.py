import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from app.tts import VOICES, _writable, ensure_audio, voice_for


def test_each_course_language_has_a_native_voice():
    assert voice_for("en-GB") == "en-GB-SoniaNeural"
    assert voice_for("en") == VOICES["en"]
    assert voice_for("fr-FR") == "fr-FR-DeniseNeural"
    assert voice_for("es-ES") == "es-ES-ElviraNeural"
    assert voice_for("de-DE") == "de-DE-KatjaNeural"
    assert voice_for("zh-CN") == "zh-CN-XiaoxiaoNeural"
    assert voice_for("cmn") == "zh-CN-XiaoxiaoNeural"
    assert voice_for("ru-RU") == "ru-RU-SvetlanaNeural"


def test_tts_caches_and_serves_with_a_long_lifetime(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_DIR", str(tmp_path))

    async def fake_synth(text, voice, dest: Path):
        assert voice in {"en-US-JennyNeural", "en-GB-SoniaNeural"}
        assert text == "Hello"
        dest.write_bytes(b"ID3" + b"hello-audio" * 20)

    monkeypatch.setattr("app.tts.synthesize", fake_synth)
    import asyncio

    first = asyncio.run(ensure_audio("Hello", "en-GB"))
    second = asyncio.run(ensure_audio("Hello", "en"))
    assert first != second
    assert asyncio.run(ensure_audio("Hello", "en-US")) == second
    assert asyncio.run(ensure_audio("Hello", "en_GB")) == first
    assert first.read_bytes().startswith(b"ID3")

    from app.main import create_app

    with TestClient(create_app()) as client:
        response = client.get("/api/tts", params={"text": "Hello", "lang": "en-US"})
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith("audio/mpeg")
        assert "max-age=31536000" in response.headers["cache-control"]
        assert response.content.startswith(b"ID3")
        missing = client.get("/api/tts", params={"text": "", "lang": "en"})
        assert missing.status_code == 400


def test_synthesis_retries_then_caches(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_DIR", str(tmp_path))
    waits: list[float] = []

    async def no_wait(seconds):
        waits.append(seconds)

    monkeypatch.setattr("app.tts.asyncio.sleep", no_wait)
    calls = {"n": 0}

    async def flaky(text, voice, dest: Path):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("edge down")
        dest.write_bytes(b"ID3" + b"bonjour" * 30)

    monkeypatch.setattr("app.tts.synthesize", flaky)
    path = asyncio.run(ensure_audio("Bonjour", "fr"))
    assert calls["n"] == 3
    assert waits == [0.3, 0.8]
    assert path.is_file()


def test_concurrent_requests_synthesize_once(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_DIR", str(tmp_path))
    started = asyncio.Event()
    release = asyncio.Event()
    calls = {"n": 0}

    async def one(text, voice, dest: Path):
        calls["n"] += 1
        started.set()
        await release.wait()
        dest.write_bytes(b"ID3" + b"hola" * 80)

    monkeypatch.setattr("app.tts.synthesize", one)

    async def both():
        first = asyncio.create_task(ensure_audio("Hola amigo", "es"))
        await started.wait()
        second = asyncio.create_task(ensure_audio("Hola amigo", "es"))
        await asyncio.sleep(0)
        release.set()
        return await asyncio.gather(first, second)

    left, right = asyncio.run(both())
    assert left == right
    assert calls["n"] == 1


def test_cache_dir_skips_an_unwritable_data_folder(tmp_path, monkeypatch):
    blocked = tmp_path / "not-a-dir"
    blocked.write_text("file")
    assert _writable(blocked / "tts") is False
    assert _writable(tmp_path / "ok") is True


def test_interrupted_listener_does_not_cancel_another(tmp_path, monkeypatch):
    from app import tts

    monkeypatch.setenv("TTS_DIR", str(tmp_path))
    monkeypatch.setenv("TTS_CACHE_MAX_BYTES", "10")
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def delayed(text, voice, dest):
        calls.append(text)
        started.set()
        await release.wait()
        dest.write_bytes(b"ID3" + b"x" * 300)

    monkeypatch.setattr(tts, "synthesize", delayed)

    async def exercise():
        first = asyncio.create_task(ensure_audio("Same scene", "en"))
        await started.wait()
        second = asyncio.create_task(ensure_audio("Same scene", "en"))
        await asyncio.sleep(0)
        first.cancel()
        await asyncio.gather(first, return_exceptions=True)
        release.set()
        assert (await second).is_file()
        assert not tts._inflight

    asyncio.run(exercise())
    assert calls == ["Same scene"]
    assert not list(tmp_path.glob("*.part"))
