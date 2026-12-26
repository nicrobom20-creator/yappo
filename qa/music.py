"""Loopback music playback with the built track, real Web Audio and a synthetic lesson voice."""
from pathlib import Path
from shutil import which
from uuid import uuid4
import os

from playwright.sync_api import expect, sync_playwright
from voice import BASE, tone


def run(browser):
    p = browser.new_page(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
    p.set_default_timeout(12000)
    requests, errors = [], []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.on("request", lambda r: requests.append(r.url) if "/music/" in r.url else None)
    p.route("https://*/**", lambda r: r.abort())
    p.route("https://telegram.org/js/telegram-web-app.js", lambda route: route.fulfill(
        content_type="application/javascript", body="""
        window.handlers = {};
        window.Telegram = {WebApp:{ready(){},expand(){},platform:"unknown",initData:"",
          onEvent(event, fn){ (window.handlers[event] ||= new Set()).add(fn); },
          offEvent(event, fn){ window.handlers[event]?.delete(fn); }
        }};
        """))
    sound = tone(2)
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=sound))
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.add_init_script("""
        window.loops = [];
        const original = AudioBufferSourceNode.prototype.start;
        AudioBufferSourceNode.prototype.start = function(...args) {
          if(this.loop) window.loops.push(this);
          return original.apply(this,args);
        };
        const create = AudioContext.prototype.createGain;
        AudioContext.prototype.createGain = function() {
          const node = create.call(this);
          this.lastGain = node.gain;
          return node;
        };
    """)
    p.goto(BASE + "/")
    music = p.locator(".map-music")
    expect(music).to_be_visible()
    assert not requests
    p.get_by_label("Выбрать город").tap()
    p.get_by_label("Выбрать город").tap()
    p.wait_for_function("() => loops.length === 1 && loops[0].context.state === 'running'")
    assert p.evaluate("Math.abs(loops[0].buffer.duration - 80) < .1")
    assert p.evaluate("loops[0].buffer.getChannelData(0).some(sample => Math.abs(sample) > .1)")
    assert len(requests) == 1
    expect(p.locator(".nw-parrot .studio-frame")).to_be_visible()

    def state(value):
        p.wait_for_function("value => loops.at(-1)?.context.state === value", arg=value)

    for event, after in (("deactivated", "suspended"), ("activated", "running")):
        p.evaluate("name => [...window.handlers[name]].forEach(fn => fn())", event)
        state(after)
    if folder := os.getenv("YAPPO_SHOTS"):
        p.screenshot(path=str(Path(folder) / "Map.png"))
    p.locator(".nw-local summary").first.tap()
    p.get_by_text("Which line goes", exact=False).tap()
    expect(p.locator(".nw-parrot.rig-speaking")).to_be_visible()
    state("suspended")
    expect(p.locator(".nw-parrot.rig-speaking")).to_have_count(0)
    state("running")
    assert p.evaluate("loops.length") == 1
    music.tap()
    state("closed")
    expect(music).to_have_accessible_name("Включить музыку")
    p.reload()
    p.get_by_label("Язык обучения").tap()
    toggle = p.get_by_label("Фоновая музыка")
    expect(toggle).not_to_be_checked()
    assert len(requests) == 1
    toggle.tap()
    state("running")
    volume = p.get_by_role("slider", name="Громкость музыки")
    volume.focus()
    volume.press("Home")
    volume.press("ArrowRight")
    expect(volume).to_have_value("2")
    p.wait_for_function("() => Math.abs(loops[0].context.lastGain.value - .01) < .002")
    p.reload()
    expect(volume).to_have_value("2")
    volume.focus()
    volume.press("End")
    state("running")
    assert p.evaluate("loops.length") == 1
    p.go_back()
    expect(music).to_be_visible()
    p.get_by_text("Практика дня", exact=True).tap()
    expect(p.locator(".journey-daily")).to_be_visible()
    assert p.evaluate("loops.every(s => s.context.state !== 'running')")
    before = len(requests)
    p.goto(BASE + "/call")
    expect(p.locator(".call-face")).to_be_visible()
    p.locator(".call-face").tap(force=True)
    assert len(requests) == before and not errors, errors
    p.close()
    print("PASS music loop, no autoplay, settings, Telegram pause, lesson voice, practice and call")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        run(browser)
        browser.close()
