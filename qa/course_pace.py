"""Use the real English scene, checks and lesson API in an isolated demo."""
import os
from pathlib import Path
from shutil import which
import uuid

from playwright.sync_api import expect, sync_playwright
from voice import BASE


def run(browser):
    full = {"width": 390, "height": 844}
    p = browser.new_page(viewport=full, is_mobile=True, has_touch=True, reduced_motion="reduce")
    p.set_default_timeout(6500)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503))
    p.add_init_script('localStorage.setItem("yappo_muted","1")')
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                placement_level="talk", age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers={"Authorization": "Bearer " + token}).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')

    def hit(label):
        p.get_by_text(label, exact=True).first.click()

    def screen(name):
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(300)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        assert p.evaluate("""() => [...document.querySelectorAll('.pace-trigger, .pace-list button, .learn-meter')]
            .every(el => { const r = el.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth })""")
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder)/(name + ".png")))

    def picker():
        p.get_by_label("Сложность урока").click()
        expect(p.get_by_role("dialog")).to_be_visible()

    p.goto(BASE + "/story/en-1-story")
    expect(p.locator(".coffee-welcome")).to_contain_text("Попросите счёт")
    screen("start")
    picker()
    expect(p.locator(".pace-list button[aria-pressed=true]")).to_contain_text("Обычные диалоги")
    screen("pace")
    hit("Продолжить")
    hit("Начать диалог")
    expect(p.locator(".cafe-question h2")).to_have_text("Would you like anything else?")
    screen("scene")
    hit("Just the bill, please.")
    hit("Дальше")
    hit("Пересесть за другой стол")
    hit("Дальше")
    hit("Just the menu, please.")
    hit("Проверить")
    expect(p.locator(".learn-bubble")).to_contain_text("Would you like")
    screen("retry")
    hit("Заказать что-нибудь ещё")
    hit("Дальше")
    hit("Just the bill, please.")
    hit("Проверить")
    expect(p.locator(".pace-change")).to_contain_text("более простых фраз")
    screen("adjusted")
    hit("Дальше по тропе")
    expect(p.locator(".learn-bubble")).to_contain_text("Hello")
    screen("easy")
    p.evaluate("localStorage.setItem('yappo_style', 'minimal')")
    p.reload()
    expect(p.locator(".minimal .learn-bubble")).to_contain_text("Hello")
    picker()
    hit("Обычные диалоги")
    screen("choose")
    p.set_viewport_size({"width": 320, "height": 530})
    screen("short")
    assert p.locator(".pace-sheet .nw-go").evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
    hit("Начать с этой сложностью")
    expect(p.locator(".learn-bubble")).to_contain_text("Could I have the bill?")
    screen("short-lesson")
    p.set_viewport_size(full)
    p.reload()
    expect(p.locator(".learn-bubble")).to_contain_text("Could I have the bill?")
    screen("mid")
    hit("Меню")
    expect(p.locator(".learn-feedback")).to_contain_text("вежливая просьба")
    screen("explain")
    p.goto(BASE + "/profile")
    expect(p.locator(".profile-pace")).to_contain_text("Обычные диалоги")
    screen("profile")
    p.locator(".profile-pace").click()
    hit("Короткие фразы")
    hit("Сохранить")
    expect(p.locator(".profile-pace")).to_contain_text("Короткие фразы")
    p.reload()
    expect(p.locator(".profile-pace")).to_contain_text("Короткие фразы")
    assert not errors, errors
    print("PASS English placement, real comprehension retry, automatic and manual changes, saved level on reload")


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which("chromium") or which("google-chrome")) as browser:
            run(browser)
