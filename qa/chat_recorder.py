"""Loopback Chromium. Telegram lifecycle with real MediaRecorder and a synthetic input."""
import os
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from voice import BASE, tone

WEBVIEW = """
const listeners = {};
window.Telegram = {WebApp:{
  platform:"android", initData:"", isActive:true, ready(){}, expand(){},
  onEvent(k, fn){ (listeners[k] ||= new Set()).add(fn); },
  offEvent(k, fn){ listeners[k]?.delete(fn); }
}};
window.fire = k => {
  Telegram.WebApp.isActive = k === "activated";
  [...(listeners[k] || [])].forEach(fn => fn());
};
window.probe = {tracks:[], opens:0, attempts:[], aborted:0};
const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
navigator.mediaDevices.getUserMedia = async options => {
  probe.opens++;
  if (probe.deny) throw new DOMException("denied", "NotAllowedError");
  const stream = await open(options);
  probe.tracks.push(...stream.getTracks());
  return stream;
};
const fetchReal = window.fetch.bind(window);
window.fetch = (url, opts) => {
  if (url === "/api/speech") {
    probe.attempts.push([...opts.body.keys()].sort().join(","));
    if (probe.stall) return new Promise((ok, fail) => {
      opts.signal.addEventListener("abort", () => {
        probe.aborted++;
        fail(new DOMException("abort", "AbortError"));
      }, {once:true});
    });
  }
  return fetchReal(url,opts);
};
"""


def screenshot(p, name):
    if folder := os.getenv("YAPPO_SHOTS"):
        p.screenshot(path=str(Path(folder) / ("chat-" + name + ".png")))


def run(browser, style):
    p = browser.new_page(viewport={"width": 360, "height": 640}, is_mobile=True, has_touch=True)
    p.set_default_timeout(8500)
    errors, uploads, changes, sent, voices = [], [], [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}");localStorage.setItem("yappo_style","{style}")')
    p.add_init_script(WEBVIEW)

    def observe(request):
        if request.url.endswith("/api/settings"):
            changes.append(request.post_data_json)
        if request.url.endswith("/api/chat"):
            sent.append(request.post_data_json)
        if "/api/tts" in request.url:
            voices.append((request.method, "text=" in request.url,
                           request.headers.get("authorization") == auth["Authorization"]))

    def speech(route):
        raw = route.request.post_data_buffer
        assert b"audio/webm" in raw and b"en-US" in raw and len(raw) > 500
        assert b"Draft" not in raw and b"practice-gate" not in raw
        assert route.request.headers.get("authorization") == auth["Authorization"]
        uploads.append(len(raw))
        route.fulfill(json={"text": "Where is gate five?"})

    p.on("request", observe)
    p.route("**/api/speech", speech)
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=tone(1)))
    p.goto(BASE + "/chat?scene=practice-gate")
    text = p.get_by_role("textbox", name="Твой ответ")
    mic = p.get_by_role("button", name="Микрофон")
    stop = p.locator(".dictation .record-dot").locator("..")
    send = p.get_by_role("button", name="Отправить", exact=True)
    call = p.get_by_role("button", name="Позвонить")
    text.fill("Draft")
    mic.tap()
    p.get_by_text("Продолжить текстом", exact=True).tap()
    assert not changes and p.evaluate("probe.opens === 0")
    mic.tap()
    p.get_by_text("Разрешить обработку голоса", exact=True).tap()
    expect(mic).to_be_enabled()
    assert changes == [{"consent_voice": True}] and p.evaluate("probe.opens === 0")
    p.evaluate("probe.deny = true")
    mic.tap()
    expect(p.locator(".draft-status")).to_contain_text("Нет доступа")
    p.evaluate("probe.deny = false")
    mic.tap()
    stop.wait_for()
    expect(call).to_be_disabled()
    expect(send).to_be_disabled()
    p.evaluate("fire('deactivated')")
    mic.wait_for()
    assert p.evaluate("!document.hidden && probe.tracks.every(t => t.readyState === 'ended')")
    assert not uploads and not sent
    p.evaluate("fire('activated'); probe.stall = true")
    mic.tap()
    stop.wait_for()
    p.wait_for_timeout(650)
    stop.tap()
    p.wait_for_function("probe.attempts.length === 1")
    p.get_by_text("Отменить", exact=True).tap()
    assert p.evaluate("probe.aborted === 1")
    expect(text).to_have_value("Draft")
    p.evaluate("probe.stall = false")
    mic.tap()
    stop.wait_for()
    p.wait_for_timeout(650)
    screenshot(p, style + "-recording")
    stop.tap()
    expect(text).to_have_value("Draft Where is gate five?")
    assert len(uploads) == 1 and not sent
    assert p.evaluate("probe.tracks.every(t => t.readyState === 'ended') && probe.attempts.every(keys => keys === 'audio,lang')")
    assert p.evaluate("![JSON.stringify(localStorage),JSON.stringify(sessionStorage)].some(x => x.includes('Draft Where'))")
    screenshot(p, style + "-review")
    call.tap()
    p.wait_for_url(BASE + "/call?scene=practice-gate")
    p.get_by_label("Назад в разговор").tap()
    p.wait_for_url(BASE + "/chat?scene=practice-gate")
    expect(text).to_have_value("Draft Where is gate five?")
    text.fill("Where is gate five?")
    text.press("Shift+Enter")
    text.dispatch_event("keydown", {"key":"Enter", "isComposing":True})
    assert not sent
    text.fill("Where is gate five?")
    text.press("Enter")
    expect(p.locator(".dialogue-log .mine")).to_have_count(1)
    expect(p.locator(".theirs")).to_have_count(2)
    expect(text).to_have_value("")
    voices.clear()
    with p.expect_request("**/api/tts*") as replay:
        p.locator(".theirs button").last.tap()
    assert voices == [("POST", False, True)], voices
    assert replay.value.post_data_json["text"] == p.locator(".theirs div").last.inner_text()
    assert len(sent) == 1 and sent[0]["text"] == "Where is gate five?"
    # Android can shrink innerHeight and visualViewport.height together.
    text.fill("A longer multiline draft " * 7)
    p.set_viewport_size({"width": 320, "height": 295})
    expect(p.locator(".flat-nav")).to_be_hidden()
    expect(mic).to_be_hidden()
    screenshot(p, style + "-keyboard")
    for control in (send, text):
        assert control.evaluate("""el => {
          const r = el.getBoundingClientRect();
          return r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth &&
            [r.top+5, r.bottom-5].every(y => el.contains(document.elementFromPoint(r.x+r.width/2,y)));
        }"""), (style, control)
    p.set_viewport_size({"width": 360, "height": 640})
    expect(p.locator(".flat-nav")).to_be_visible()
    expect(mic).to_be_visible()
    assert not errors, errors
    p.close()
    print("PASS", style, "Telegram dictation consent, stop, cancel, review, call return, send and replay", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        path = Path(folder) / "probe.wav"
        path.write_bytes(tone(12))
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"), args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
            "--autoplay-policy=no-user-gesture-required", "--use-file-for-fake-audio-capture=" + str(path)])
        for variant in ("world", "minimal"):
            run(browser, variant)
        browser.close()
