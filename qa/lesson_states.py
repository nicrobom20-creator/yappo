"""Small-screen regression of timer, sentence retries and subsequent stages."""
from shutil import which
import uuid
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3033"


def run(browser):
    p = browser.new_page(viewport={"width": 360, "height": 780}, reduced_motion="reduce")
    p.set_default_timeout(6000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    p.add_init_script('Object.defineProperty(window,"speechSynthesis",{value:undefined})')
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers={"Authorization":"Bearer "+token}).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    lesson = dict(id="en-life-1", title="В кафе", city="london", xp=20, tts="en-US", steps=[
        dict(type="speed", prompt="Чай", options=["Tea", "Coffee", "Water"], answer=0, seconds=3),
        dict(type="match", prompt="Найдите пары", pairs=[
            dict(left="Water", right="Вода"), dict(left="Tea", right="Чай"), dict(left="Coffee", right="Кофе")]),
        dict(type="build", ru="Два чая", answer=["Two", "teas"], extra=[]),
        dict(type="speak", phrase="Thank you", translation="Спасибо"),
    ])
    p.route("**/api/lessons/en-life-1", lambda r: r.fulfill(json=lesson))
    p.goto(BASE + "/trial/en-life-1")
    def click(text):
        p.get_by_text(text, exact=True).first.click()
    p.locator("button.choice-btn").filter(has_text="Tea").first.click()
    click("Проверить")
    p.wait_for_timeout(3300)
    assert not p.get_by_text("Время вышло").count()
    click("Дальше")
    click("Вода")
    click("Tea")
    p.get_by_text("Попробуйте другую пару", exact=True).wait_for()
    assert not p.locator(".is-matched").count()
    click("Вода")
    click("Water")
    assert p.locator(".is-matched").count() == 2
    click("Coffee")
    click("Кофе")
    click("Tea")
    click("Чай")
    p.locator("button.tile-token").first.wait_for()
    assert not p.get_by_text("Two teas", exact=True).count()
    for _ in range(5):
        click("teas")
        click("Проверить")
        p.get_by_text("Two teas", exact=True).wait_for()
        click("Ещё раз")
    p.wait_for_timeout(850)
    click("Two")
    click("teas")
    click("Проверить")
    click("Дальше")
    p.locator(".speak-stage").wait_for()
    click("Говорить")
    p.locator(".speak-foot").filter(has_text="обработку голоса").wait_for()
    assert not p.get_by_text("Проверка понимания").count()
    assert not errors, errors
    print("PASS timer, no answer preview, five retries, next speaking step")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        run(browser)
        browser.close()
