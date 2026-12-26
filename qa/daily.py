"""Loopback smoke test. Submit all rows, review and open the matching practice scene."""
import os
from pathlib import Path
from uuid import uuid4
from shutil import which
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3033"


def run(browser, language, mascot):
    context = browser.new_context(viewport={"width": 375, "height": 812}, reduced_motion="reduce" if mascot == "cat" else "no-preference")
    page = context.new_page()
    page.set_default_timeout(7000)
    errors = []
    strips = []
    page.on("request", lambda r: strips.append(r.url) if "-joints.webp" in r.url else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("https://*/**", lambda r: r.abort())
    page.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    token = page.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    data = dict(language=language, mascot=mascot, daily_goal=10, timezone="UTC", consent_voice=False,
                age_band="teen", consent_terms=True)
    assert page.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    page.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')

    def check(name):
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(400)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("YAPPO_SHOTS"):
            page.screenshot(path=str(Path(folder) / (mascot + "-" + name + ".png")))

    page.goto(BASE + "/")
    guide = page.locator(".map-guide")
    guide.locator(".studio-still" if mascot == "cat" else ".studio-motion").wait_for()
    if mascot == "parrot":
        check("map")
    if language in ("en", "de"):
        page.evaluate("document.fonts.ready")
        for width, height in ((320, 530), (360, 580), (375, 627), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_function("""() => {
                const rect = sel => document.querySelector(sel).getBoundingClientRect();
                return rect(".nw-now .nw-go").bottom + 4 <= rect(".flat-nav").top &&
                    rect(".journey-node.upcoming-0").bottom <= rect(".greet-guide").top;
            }""")
            assert page.locator(".flat-tab").evaluate_all("""tabs => tabs.every(tab =>
                tab.scrollWidth <= tab.clientWidth && tab.clientHeight >= 44
            )"""), (language, width, height)
        page.set_viewport_size({"width": 375, "height": 812})
    page.get_by_role("button", name="Поздороваться со спутником").click()
    response = guide.get_by_role("status")
    response.locator("span").wait_for()
    assert response.inner_text().strip() == {
        "en": "Hello!", "fr": "Salut !", "es": "¡Hola!", "de": "Hallo!", "zh": "你好！", "it": "Ciao!"
    }[language]
    assert response.locator("span").get_attribute("lang") == language
    if mascot == "cat":
        assert not strips
        assert not guide.evaluate("el => el.getAnimations({subtree:true}).length")
    if language == "en":
        guide.locator(".studio-joy").wait_for()
        guide.locator(".studio-idle").wait_for()
        assert not response.inner_text()
        assert len(strips) == 1

    page.get_by_text("Практика дня", exact=True).click()
    rig = page.locator(".journey-daily .rig-" + mascot)
    rig.wait_for()
    if mascot == "parrot":
        rig.locator(".studio-frame").wait_for()
    check("daily")
    assert rig.evaluate("(e) => e.getAnimations({subtree:true}).length > 0") == (mascot != "cat")
    for i in range(3):
        page.locator("section .choice-btn").first.click()
        page.get_by_text("Дальше", exact=True).click()
    check("build")
    for button in page.locator("section .choice-btn").all():
        button.click()
    with page.expect_response("**/api/daily/complete") as posted:
        page.get_by_text("Проверить", exact=True).click()
    result = posted.value.json()
    assert len(result["review"]) == 4 and not result["used_free_lesson"]
    page.get_by_text("Продолжить разговор", exact=True).click()
    page.get_by_text("Позвонить", exact=True).wait_for()
    assert result["scene"] in page.url
    page.get_by_text("Позвонить", exact=True).click()
    page.get_by_text("Разрешить голос в настройках", exact=True).wait_for()
    page.locator('button[aria-pressed="true"]').wait_for()
    assert result["scene"] in page.url
    if mascot == "parrot":
        page.locator(".call-face .studio-frame").wait_for()
    check("call")
    assert not errors, errors
    print("PASS daily", language, mascot, result["scene"], flush=True)
    context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for code, friend in zip(["en", "zh", "it", "fr", "es", "de"], ["parrot", "fox", "bunny", "bear", "cat", "parrot"]):
            run(browser, code, friend)
        browser.close()
