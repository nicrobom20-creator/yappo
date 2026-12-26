"""Old cabinet routes and new practice flow with disposable loopback accounts."""
from shutil import which
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:3033"


def run(browser):
    p = browser.new_page(viewport={"width": 320, "height": 700}, reduced_motion="reduce")
    p.set_default_timeout(10000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(type(exc).__name__))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))

    def check_layout():
        p.evaluate("document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    p.goto(BASE + "/partners")
    p.get_by_role("link", name="Создать кабинет").click()
    email = uuid4().hex + "@example.com"
    password = uuid4().hex
    p.get_by_placeholder("Название канала").fill("Test club")
    p.get_by_placeholder("Почта или телефон").fill(email)
    p.get_by_placeholder("Пароль", exact=True).fill(password)
    check_layout()
    with p.expect_response(BASE + "/api/partners/register") as created:
        p.locator('form button[type="submit"]').click()
    assert created.value.ok
    p.wait_for_url(BASE + "/partners/dashboard")
    expect(p.locator(".p-who")).to_contain_text("Test club")
    check_layout()
    p.get_by_text("Выйти", exact=True).first.click()
    p.wait_for_url(BASE + "/partners")
    p.goto(BASE + "/partners/login")
    p.get_by_placeholder("Почта или телефон").fill(email)
    p.get_by_placeholder("Пароль", exact=True).fill(password)
    p.locator('form button[type="submit"]').click()
    p.wait_for_url(BASE + "/partners/dashboard")
    expect(p.locator(".p-who")).to_contain_text("Test club")
    assert p.request.get(BASE + "/api/me").status == 401
    print("PASS partner signup, logout, login and separate cookie session", flush=True)

    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    assert p.request.post(BASE + "/api/onboarding", headers=headers, data=dict(
        language="en", mascot="parrot", daily_goal=33, timezone="UTC", age_band="teen", consent_terms=True)).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.goto(BASE + "/profile")
    p.get_by_text("Практика по уровню и грамоты", exact=True).click()
    with p.expect_response(BASE + "/api/lesson/next") as opened:
        p.get_by_text("Перейти к заданиям").click()
    steps = opened.value.json()["steps"]
    for i, step in enumerate(steps):
        with p.expect_response(BASE + "/api/lesson/answer") as response:
            if step["type"] == "build":
                p.locator(".tile-token").first.wait_for()
                for tile in p.locator(".tile-token").all():
                    tile.click()
                p.get_by_text("Проверить", exact=True).click()
            else:
                p.locator("section .choice-btn").first.click()
        assert response.value.ok, (i, response.value.status)
        last = i == len(steps) - 1
        p.get_by_text("Завершить практику" if last else "Дальше", exact=True).click()
        check_layout()
    assert p.request.get(BASE + "/api/level", headers=headers).json()["answers"] == len(steps)
    assert not errors, errors
    print("PASS adaptive practice", len(steps), flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        run(browser)
        browser.close()
