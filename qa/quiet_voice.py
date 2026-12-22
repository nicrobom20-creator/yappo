"""Loopback lesson. A real MediaRecorder captures two soft syllables from Web Audio."""
from shutil import which
import uuid
from playwright.sync_api import sync_playwright, expect
from voice import BASE, tone


def check(browser):
    p = browser.new_page(viewport={"width": 375, "height": 720}, is_mobile=True, has_touch=True)
    p.set_default_timeout(7000)
    p.route("https://**", lambda r: r.abort())
    sound = tone(5)
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=sound))
    uploads, errors = [], []
    p.on("pageerror", lambda error: errors.append(str(error)))

    def recognize(route):
        uploads.append(len(route.request.post_data_buffer))
        route.fulfill(json={"text": "Good morning"})

    p.route("**/api/speech", recognize)
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.add_init_script("""
        Object.defineProperty(window, 'webkitSpeechRecognition', {value:undefined});
        Object.defineProperty(window, 'SpeechRecognition', {value:undefined});
        navigator.mediaDevices.getUserMedia = async () => {
          const ctx = new AudioContext();
          await ctx.resume();
          const dest = ctx.createMediaStreamDestination();
          const osc = ctx.createOscillator(), gain = ctx.createGain();
          osc.connect(gain); gain.connect(dest);
          const now = ctx.currentTime;
          gain.gain.value = 0;
          for (const [t,v] of [[.12,.013],[.5,0],[1,.013],[1.45,0]])
            gain.gain.setValueAtTime(v,now+t);
          osc.start(); osc.stop(now + 1.45);
          window.track = dest.stream.getAudioTracks()[0];
          window.started = performance.now();
          return dest.stream;
        };
        const send = window.fetch;
        window.fetch = (...args) => {
          if (String(args[0]).endsWith('/api/speech')) window.uploadAt = performance.now();
          return send(...args);
        };
    """)
    p.goto(BASE + "/story/en-1-story")
    p.locator(".story-avatar.rig-speaking").wait_for()
    p.get_by_text("Начать диалог", exact=True).click()
    p.get_by_text("Повторить за Оливером", exact=True).click()
    p.locator(".story-avatar.rig-point.rig-speaking").wait_for()
    p.get_by_label("Сказать вслух").click()
    expect(p.locator(".mic-stop")).to_be_visible()
    expect(p.locator(".rig-speaking")).to_have_count(0)
    p.wait_for_function("() => document.querySelector('.mic-level')?.style.transform !== 'scale(1)' && !!document.querySelector('.mic-level')")
    expect(p.locator('[role=status]').filter(has_text="Good morning")).to_be_visible()
    duration = p.evaluate("window.uploadAt - window.started")
    assert 2180 <= duration < 4200, duration
    assert len(uploads) == 1 and uploads[0] > 600 and p.evaluate('track.readyState === "ended"')
    assert not errors, errors
    print("PASS interrupt TTS, soft signal, pause, auto-stop, release, upload after", round(duration), "ms")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        check(browser)
        browser.close()
