"""Loopback demo. Check controls, opt-in and keyboard in both versions of the call screen."""
import os
from pathlib import Path
from shutil import which
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from voice import BASE, tone


def shot(page, name):
    if folder := os.getenv("YAPPO_SHOTS"):
        page.screenshot(path=str(Path(folder) / (name + ".png")))


def run(browser, style):
    p = browser.new_page(viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True)
    p.set_default_timeout(6500)
    errors, changes = [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(content_type="audio/wav", body=tone(1)))
    p.on("request", lambda r: changes.append(r.post_data_json) if r.url.endswith("/api/settings") else None)
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                age_band="teen", consent_terms=True)
    auth = {"Authorization": "Bearer " + token}
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}");localStorage.setItem("yappo_style","{style}")')
    p.add_init_script("""
        window.opens = 0;
        Object.defineProperty(window,"SpeechRecognition",{value:undefined});
        Object.defineProperty(window,"webkitSpeechRecognition",{value:undefined});
        navigator.mediaDevices.getUserMedia = async () => {
          window.opens++;
          throw new DOMException("denied", "NotAllowedError");
        };
    """)
    p.goto(BASE + "/call?scene=practice-gate")
    status = p.locator(".call-meter [role=status]")
    line = p.locator("#call-line")
    gear = p.get_by_role("button", name="Настройки голоса")
    consent = p.get_by_text("Разрешить голос в настройках", exact=True)
    consent.wait_for()
    sky = p.locator(".voice-room > .city-air")
    if style == "world":
        expect(sky).to_have_css("pointer-events", "none")
        expect(sky).to_have_css("z-index", "-1")
        p.emulate_media(reduced_motion="reduce")
        expect(sky).to_have_count(0)
        p.emulate_media(reduced_motion="no-preference")
        expect(sky).to_have_count(1)
    else:
        expect(sky).to_have_count(0)
    line.fill("My draft")
    p.get_by_label("Включить голос").tap()
    shot(p, style + "-opt-in")
    p.get_by_text("Продолжить текстом", exact=True).tap()
    expect(line).to_have_value("My draft")
    assert not changes and p.evaluate("window.opens === 0")
    consent.tap()
    p.get_by_text("Разрешаю обработку голоса", exact=True).tap()
    mic = p.get_by_label("Сказать вслух")
    mic.wait_for()
    assert changes == [{"consent_voice": True}] and p.evaluate("window.opens === 0")
    mic.tap()
    expect(status).to_contain_text("Нет доступа")
    assert p.evaluate("window.opens === 1")
    expect(line).to_have_value("My draft")
    shot(p, style + "-denied")
    p.get_by_text("медленно", exact=True).tap()
    p.get_by_text("Остановить голос", exact=False).tap()
    line.fill("")
    p.evaluate("document.activeElement.blur()")
    p.evaluate("document.fonts.ready")
    for w, h in ((320, 530), (360, 640), (390, 844), (430, 932), (1280, 800)):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_function("() => Math.abs(document.querySelector('.voice-room').offsetHeight - innerHeight) <= 1")
        shot(p, f"{style}-{w}")
        assert p.evaluate("""() => {
          const inside = el => {
            const b = el.getBoundingClientRect();
            return b.top >= 0 && b.bottom <= innerHeight+1 && b.left >= 0 && b.right <= innerWidth+1;
          };
          return document.documentElement.scrollWidth <= innerWidth &&
            [...document.querySelectorAll(".voice-controls button,.voice-text,.voice-header,.voice-replay")].every(inside);
        }"""), (style, w, h)
    p.set_viewport_size({"width": 320, "height": 530})
    p.get_by_text("перевод", exact=True).tap()
    p.get_by_text("Подсказка", exact=True).tap()
    shot(p, style + "-help")
    line.fill("Where is gate five?")
    p.set_viewport_size({"width": 320, "height": 295})
    p.wait_for_function("() => document.querySelector('#call-line').getBoundingClientRect().bottom <= innerHeight")
    shot(p, style + "-keyboard")
    p.get_by_text("Ответить", exact=True).tap()
    p.set_viewport_size({"width": 320, "height": 530})
    p.get_by_text("It's on your left.", exact=True).wait_for()
    p.get_by_text("Завершить разговор", exact=True).tap()
    expect(p.locator(".call-summary")).to_be_visible()
    shot(p, style + "-recap")
    p.get_by_label("Продолжить разговор").tap()
    gear.tap()
    p.get_by_text("Отозвать согласие на обработку голоса", exact=True).tap()
    consent.wait_for()
    assert changes == [{"consent_voice": True}, {"consent_voice": False}] and p.evaluate("window.opens === 1")
    p.get_by_text("Завершить разговор", exact=True).tap()
    p.get_by_text("К диалогам", exact=True).tap()
    p.wait_for_url(BASE + "/chat?scene=practice-gate")
    # A failed load and a missing narrator must not block scene selection or text.
    p.route("**/api/scenes", lambda r: r.abort())
    p.goto(BASE + "/call?scene=practice-gate")
    p.get_by_label("Обновить").wait_for()
    p.unroute("**/api/scenes")
    p.get_by_label("Обновить").tap()
    p.locator(".voice-header h1 button").tap()
    shot(p, style + "-scenes")
    p.locator(".voice-options").get_by_text("Паспортный контроль", exact=False).tap()
    p.wait_for_url(BASE + "/call?scene=passport")
    p.locator(".rig-speaking").wait_for()
    p.get_by_text("Остановить голос", exact=False).tap()
    p.get_by_text("перевод", exact=True).tap()
    shot(p, style + "-long-opening")
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    line.fill("This is an unusually long reply " * 12)
    p.get_by_text("Ответить", exact=True).tap()
    transcript = p.locator("details.voice-heard")
    transcript.wait_for()
    consent.wait_for()
    assert p.evaluate("""() => {
      const line = document.querySelector(".voice-replay").getBoundingClientRect();
      const area = document.querySelector(".voice-conversation").getBoundingClientRect();
      return line.top >= area.top-1 && line.top < area.bottom && document.documentElement.scrollWidth <= innerWidth;
    }""")
    shot(p, style + "-long-reply")
    transcript.locator("summary").tap()
    expect(transcript.locator("p")).to_have_text(("This is an unusually long reply " * 12).strip())
    assert p.evaluate("document.querySelector('.voice-controls').getBoundingClientRect().bottom <= innerHeight")
    p.get_by_label("Назад в разговор").tap()
    p.wait_for_url(BASE + "/chat?scene=passport")
    assert not errors, errors
    p.close()
    print("PASS", style, "viewport, consent, denial, keyboard, recap, voice settings and exit", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        for variant in ("world", "minimal"):
            run(browser, variant)
        browser.close()
