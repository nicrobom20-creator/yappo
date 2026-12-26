"""Loopback demo only. Real Chromium MediaRecorder with synthetic input. No vendor calls."""
import io
import math
import os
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


def onboard(p):
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')


def exercise(browser):
    context = browser.new_context(viewport={"width": 360, "height": 780})
    p = context.new_page()
    p.set_default_timeout(6000)
    errors, uploads, calls = [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: calls.append(r.url) if r.url.endswith("/api/call") else None)
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=tone(1)))
    onboard(p)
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
    speaking = p.locator(".rig-speaking")
    speaking.wait_for()
    # First touch must not replace the greeting with the silent iOS unlock clip.
    speaking.first.dispatch_event("pointerdown", {"pointerType": "touch"})
    expect(speaking).to_have_count(0, timeout=3500)
    p.get_by_text("медленно", exact=True).click()
    speaking.wait_for()
    assert not calls
    mic.scroll_into_view_if_needed()
    before = mic.bounding_box()
    mic.click()
    stop.wait_for()
    p.locator(".call-signal").wait_for()
    if folder := os.getenv("YAPPO_SHOTS"):
        p.screenshot(path=str(Path(folder) / "world-recording.png"))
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
    p.fill("#call-line", "Don't send this draft")
    mic.click()
    stop.wait_for()
    p.wait_for_timeout(750)
    stop.click()
    p.get_by_text("Ты · Where is gate five?", exact=True).wait_for()
    assert p.input_value("#call-line") == "Don't send this draft"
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
    assert p.input_value("#call-line") == "Don't send this draft"
    expect(p.get_by_text("Ответов сегодня осталось", exact=False)).to_contain_text("13")
    assert len(uploads) == 3 and len(calls) == 1
    mode = "invalid"
    mic.click()
    stop.wait_for()
    p.wait_for_timeout(750)
    stop.click()
    expect(status).to_contain_text("получить ответ")
    assert p.input_value("#call-line") == "Don't send this draft"
    p.get_by_text("Сменить черновик",exact=True).click()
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


def interruptions(browser):
    """Emulate WebView lifecycle and Web Speech timing. Chromium still records the audio."""
    p = browser.new_page(viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True)
    p.set_default_timeout(6000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    onboard(p)
    p.add_init_script("""
        const listeners = {};
        window.Telegram = {WebApp:{
          platform:"ios", initData:"", isActive:true, ready(){}, expand(){},
          onEvent(kind, fn){ (listeners[kind] ||= new Set()).add(fn); },
          offEvent(kind, fn){ listeners[kind]?.delete(fn); }
        }};
        window.fire = kind => {
          Telegram.WebApp.isActive = kind === "activated";
          [...(listeners[kind] || [])].forEach(fn => fn());
        };
        window.probe = {tracks:[], spoken:[], uploads:0, cancels:0, resumes:0, prompts:0,
                        watchers:() => listeners.deactivated?.size ?? 0};
        const synth = new EventTarget();
        synth.getVoices = () => probe.loaded ? [{lang:"en-US", localService:true, name:"Local"}] : [];
        synth.speak = u => {
          probe.spoken.push(performance.now()-probe.started);
          u.onstart?.();
          setTimeout(() => { u.onend?.(); probe.finished = true; }, 120);
        };
        synth.cancel = () => {};
        Object.defineProperty(window, "speechSynthesis", {value:synth});
        Object.defineProperty(window, "SpeechSynthesisUtterance", {value:class {}});
        const call = window.fetch.bind(window);
        window.fetch = (url, opts) => {
          if (url.startsWith("/api/tts")) {
            probe.started = performance.now();
            setTimeout(() => { probe.loaded = true; synth.dispatchEvent(new Event("voiceschanged")); }, 180);
            return new Promise((ok, fail) => opts.signal.addEventListener("abort", () => {
              probe.cancels++;
              fail(new DOMException("abort","AbortError"));
            }, {once:true}));
          }
          if (url === "/api/speech") { probe.uploads++; return Promise.resolve(Response.json({text:""})); }
          if (url === "/api/call") {
            probe.sent = JSON.parse(opts.body).text;
            return Promise.resolve(Response.json({detail:"QA"}, {status:409}));
          }
          return call(url, opts);
        };
        window.AudioContext = class {
          constructor(){
            if (!probe.allowContext) throw new DOMException("unavailable","NotSupportedError");
            this.state = "interrupted";
          }
          async resume(){ probe.resumes++; this.state = "running"; }
        };
        const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia = async options => {
          probe.prompts++;
          if (probe.lateError) {
            return new Promise((ok, fail) => { probe.reject = () => fail(new DOMException("", "OverconstrainedError")); });
          }
          const stream = await open(options);
          probe.tracks.push(...stream.getTracks());
          return stream;
        };
    """)
    p.goto(BASE + "/call?scene=practice-gate")
    p.wait_for_function("probe.finished", timeout=2500)
    latency = p.evaluate("probe.spoken[0]")
    assert 300 < latency < 1600 and p.evaluate("probe.cancels === 1"), latency
    idle = p.evaluate("probe.watchers()")
    assert idle > 0, "Telegram deactivation listener missing"
    mic = p.get_by_label("Сказать вслух")
    stop = p.get_by_label("Остановить запись")
    status = p.get_by_role("status").first
    mic.tap()
    stop.wait_for()
    # Telegram sometimes minimizes without visibilitychange or pagehide.
    p.evaluate("fire('deactivated')")
    expect(status).to_contain_text("отменена")
    assert p.evaluate("!document.hidden && probe.tracks.length && probe.tracks.every(t => t.readyState === 'ended')")
    assert p.evaluate("n => probe.uploads === 0 && probe.watchers() === n", idle)
    p.evaluate("fire('activated'); probe.allowContext = true; probe.lateError = true")
    mic.tap()
    p.wait_for_function("!!probe.reject")
    p.evaluate("fire('deactivated'); probe.reject()")
    expect(status).to_contain_text("отменена")
    assert p.evaluate("probe.prompts === 2 && probe.resumes > 0 && probe.uploads === 0")
    # A browser can supply a final result without ever delivering the separate end event.
    p.evaluate("""() => {
      fire("activated");
      Telegram.WebApp.platform = "unknown";
      window.SpeechRecognition = class {
        start(){
          this.onstart();
          this.onresult({results:[Object.assign([{transcript:"Where is my gate?"}], {isFinal:true})]});
        }
        stop(){ probe.stopped = true; }
      };
    }""")
    mic.tap()
    p.wait_for_function("probe.sent === 'Where is my gate?' && probe.stopped", timeout=1500)
    assert p.evaluate("n => probe.uploads === 0 && probe.watchers() === n", idle)
    assert not errors, errors
    print(f"PASS late local voice {latency:.0f} ms, deactivation, late denial, interrupted audio, final without end")
    p.close()


if __name__ == "__main__":
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        path = Path(folder) / "probe.wav"
        path.write_bytes(tone(12))
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"), args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
            "--autoplay-policy=no-user-gesture-required", "--use-file-for-fake-audio-capture=" + str(path)])
        exercise(browser)
        interruptions(browser)
        browser.close()
