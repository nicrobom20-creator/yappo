"""Check the real pre-login flow on an isolated local Mini App."""
from shutil import which

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3033"
CORRECT = ("You're welcome!", "Is the station far from here?", "missed", "since",
           "where the bus stops", "Я собирался уходить, когда зазвонил телефон.",
           "wouldn’t have missed", "Столик забронировали зря.")


def exercise(browser, mode):
    context = browser.new_context(viewport={"width": 360, "height": 740}, has_touch=True, is_mobile=True)
    p = context.new_page()
    p.set_default_timeout(7000)
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    p.add_init_script('Object.defineProperty(window,"speechSynthesis",{value:undefined})')
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))

    def click(text):
        p.get_by_text(text, exact=True).first.click()

    try:
        p.goto(BASE)
        click("14–17")
        p.locator(".checks button").first.click()
        click("Поехали")
        if mode == "other":
            click("Китайский")
        click("Выбрать цель, уровень и время")
        click("Дальше")
        click("Знаю базу")
        quiz = "Проверить английский · 8 вопросов"
        if mode == "other":
            assert not p.get_by_text(quiz).count()
            click("Дальше")
        else:
            click(quiz)
            if mode == "offline":
                p.route("**/api/placement/english", lambda route: route.abort())
            for option in CORRECT:
                click(option)
                assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            if mode == "accept":
                p.get_by_text("Верно 8 из 8.", exact=True).wait_for()
                click("Принять рекомендацию")
            else:
                p.get_by_text("Не удалось проверить ответы", exact=False).wait_for()
                click("Выбрать уровень самому")
                click("Дальше")
        p.get_by_text("Шаг 4 из 4", exact=True).wait_for()
        minutes = p.get_by_label("Своё время в минутах")
        minutes.fill("37")
        p.get_by_label("Увеличить на 5 минут").click()
        assert minutes.input_value() == "42"
        assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        with p.expect_response(lambda r: r.url.endswith("/api/onboarding")) as saved:
            click("Начать первый урок")
        assert saved.value.ok
        me = saved.value.json()
        assert me["daily_goal"] == 42
        assert me["placement_level"] == ("confident" if mode == "accept" else "base")
        assert me["language"] == ("zh" if mode == "other" else "en")
        assert not errors, errors
        print("Placement", mode, "OK", flush=True)
    except Exception:
        print(p.locator("body").inner_text()[:600], errors)
        raise
    finally:
        context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for mode in ("accept", "offline", "other"):
            exercise(browser, mode)
        browser.close()
