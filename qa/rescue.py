"""Loopback only. Real course data, simulated time window and saving outcomes."""
import os
from pathlib import Path
from shutil import which
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from voice import BASE


def run(browser, style, language):
    p = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    p.set_default_timeout(8000)
    errors, paid, turns = [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    data = dict(language=language, mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                age_band="teen", consent_terms=True)
    user = p.request.post(BASE + "/api/onboarding", data=data, headers=headers).json()
    payload = p.request.get(BASE + "/api/shield", headers=headers).json()
    shield = payload["shield"]
    shield.update(open=True, eligible=True, streak=4, coins=40)
    steps = payload["lesson"]["steps"]
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}");localStorage.setItem("yappo_style","{style}")')

    def check(name):
        p.evaluate("document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder) / f"rescue-{style}-{name}.png"))

    def shield_route(route):
        if route.request.method == "GET":
            route.fulfill(json=payload)
        else:
            paid.append(route.request.post_data_json)
            route.fulfill(json={"user": dict(user, coins=10, streak=4), "paid": 30})

    def finish(route):
        turns.append(route.request.post_data_json)
        if len(turns) == 1:
            route.abort()
        else:
            route.fulfill(json={"saved": True, "xp": 8, "missed": 1, "user": dict(user, streak=5)})

    p.route("**/api/shield", shield_route)
    p.route("**/api/rescue/complete", finish)
    p.goto(BASE + "/rescue")
    start = p.get_by_text("Начать практику", exact=True)
    start.wait_for()
    check("intro")
    p.set_viewport_size({"width": 320, "height": 530})
    check("small")
    start.tap()
    advance = p.locator(".rescue-primary")
    answers = [step["answer"] for step in steps]
    wrong = (answers[0] + 1) % 3
    for i, index in enumerate(answers):
        expect(p.locator(".rescue-task h2")).to_have_text(steps[i]["prompt"])
        options = p.locator(".rescue-choices button")
        if i == 0:
            options.nth(wrong).tap()
            expect(advance).to_be_disabled()
            expect(p.locator(".rescue-feedback")).to_contain_text(steps[i]["meanings"][wrong])
            check("correction")
        options.nth(index).evaluate("button => { button.click(); button.click(); button.click(); }")
        expect(advance).to_be_enabled()
        if i == 1:
            check("feedback")
        advance.evaluate("button => { button.click(); button.click(); }")
    p.locator(".rescue-error").wait_for()
    assert len(turns) == 1
    advance.tap()
    p.get_by_text("Практика завершена", exact=True).wait_for()
    assert len(turns) == 2 and turns[0] == turns[1]
    assert turns[1]["answers"] == answers and turns[1]["first"] == [wrong, *answers[1:]]
    check("done")
    p.goto(BASE + "/rescue?shield=1")
    buy = p.get_by_text("Потратить 30 монет", exact=True)
    buy.wait_for()
    check("shield")
    assert not paid
    buy.evaluate("button => { button.click(); button.click(); }")
    p.get_by_text("Щит действует", exact=True).wait_for()
    assert paid == [{"expected_cost":30, "day":shield["day"]}]
    shield.update(open=False, held_today=True, eligible=False, protected=True)
    p.reload()
    p.get_by_text("Щит уже действует", exact=True).wait_for()
    expect(buy).to_have_count(0)
    assert not errors, errors
    p.close()
    print("PASS rescue", style, language, "correction, rapid taps, retry, price confirmation and shield", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        run(browser, "world", "zh")
        run(browser, "minimal", "fr")
        browser.close()
