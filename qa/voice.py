"""Loopback demo only. Real Chromium MediaRecorder with synthetic input. No vendor calls."""
import io
import math
import struct
import uuid
import wave
from shutil import which
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:3033"


def tone(seconds):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 44100, 0, "NONE", ""))
        sample = b"".join(struct.pack("<h", int(11000 * math.sin(i * 2 * math.pi * 440 / 44100)))
                          for i in range(44100))
        w.writeframes(sample * seconds)
    return buf.getvalue()


def exercise(browser):
    context = browser.new_context(viewport={"width": 360, "height": 780})
    p = context.new_page()
    p.set_default_timeout(6000)
    errors, uploads, calls = [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: calls.append(r.url) if r.url.endswith("/api/call") else None)
    p.route("https://**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=tone(1)))
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.add_init_script("""
        Object.defineProperty(window, 'webkitSpeechRecognition', {value:undefined});
        Object.defineProperty(window, 'SpeechRecognition', {value:undefined});
        window.tracks = [];
        const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia = async args => {
          if (window.deny) throw new DOMException('Denied','NotAllowedError');
          const stream = await open(args);
          tracks.push(...stream.getTracks());
          if (window.delay) await new Promise(resolve => setTimeout(resolve, 900));
          return stream;
        };
    """)
    mode = "ok"

    def speech(route):
        raw = route.request.post_data_buffer
        assert b"audio/webm" in raw and len(raw) > 500 and b"en-US" in raw
        assert b'name="turn"' in raw and b'"scene":"practice-gate"' in raw
        uploads.append(len(raw))
        if mode == "ok":
            route.fulfill(json={"text": "Where is gate five?"})
        elif mode == "combined":
            route.fulfill(json={"text": "How far is it?", "turn": {
                "reply": "Just around the corner.", "source": "demo", "correction": None,
                "hint_ru": "", "call_limit": 180, "call_seconds": 24}})
        elif mode == "invalid":
            route.fulfill(json={"text": "Keep this phrase", "turn": {}})
        elif mode == "offline":
            route.continue_()
        else:
            route.abort()

    p.route("**/api/speech", speech)
    p.goto(BASE + "/call?scene=practice-gate")
    status = p.get_by_role("status").first
    mic = p.get_by_label("Сказать вслух")
    stop = p.get_by_label("Остановить запись")
    cancel = p.get_by_text("Отменить запись", exact=True)
    p.locator(".rig-speaking").wait_for()
    assert not calls
    mic.scroll_into_view_if_needed()
    before = mic.bounding_box()
    mic.click()
    stop.wait_for()
    p.locator(".call-signal").wait_for()
    after = stop.bounding_box()
    assert abs(before["y"] - after["y"]) <= 2, (before, after)
    assert not p.locator(".rig-speaking").count()
    cancel.click()
    expect(status).to_contain_text("отменена")
    assert p.evaluate('tracks.length > 0 && tracks.every(t=>t.readyState==="ended")')
    p.evaluate("window.delay=true")
    mic.click()
    cancel.click()
    p.wait_for_timeout(1200)
    assert p.evaluate('tracks.length===2 && tracks.every(t=>t.readyState==="ended")')
    assert not uploads
    p.evaluate("window.delay=false; window.deny=true")
    mic.click()
    expect(status).to_contain_text("Нет доступа")
    p.evaluate("window.deny=false")
    mic.click()
    stop.wait_for()
    p.wait_for_timeout(750)
    stop.click()
    p.get_by_text("Ты · Where is gate five?", exact=True).wait_for()
    assert len(uploads) == len(calls) == 1
    assert p.evaluate('tracks.every(t=>t.readyState==="ended")')
    mode = "offline"
    mic.click()
    stop.wait_for()
    p.wait_for_timeout(750)
    stop.click()
    expect(status).to_contain_text("недоступно")
    assert len(uploads) == 2 and len(calls) == 1
    mode = "combined"
    mic.click()
    stop.wait_for()
    p.wait_for_timeout(750)
    stop.click()
    p.get_by_text("Just around the corner.", exact=True).wait_for()
    expect(p.get_by_text("Ответов сегодня осталось", exact=False)).to_contain_text("13")
    assert len(uploads) == 3 and len(calls) == 1
    mode = "invalid"
    mic.click()
    stop.wait_for()
    p.wait_for_timeout(750)
    stop.click()
    expect(status).to_contain_text("получить ответ")
    assert p.input_value("#call-line") == "Keep this phrase"
    assert len(uploads) == 4 and len(calls) == 1
    mic.click()
    stop.wait_for()
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    expect(status).to_contain_text("отменена")
    assert p.evaluate('tracks.every(t=>t.readyState==="ended")')
    p.route("**/api/call", lambda r: r.abort())
    p.fill("#call-line", "I am here")
    p.get_by_text("Ответить", exact=True).click()
    expect(status).to_contain_text("Проверь связь")
    assert p.input_value("#call-line") == "I am here"
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    print("PASS voice, cancel, late permission, denial, WebM, scene, playback, 503, pagehide, draft", uploads)
    context.close()


if __name__ == "__main__":
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        path = Path(folder) / "probe.wav"
        path.write_bytes(tone(12))
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"), args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
            "--autoplay-policy=no-user-gesture-required", "--use-file-for-fake-audio-capture=" + str(path)])
        exercise(browser)
        browser.close()
