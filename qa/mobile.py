"""Run only with an isolated demo server. No audio or external services."""
from shutil import which

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3033"
COURSES = {"zh": "Китайский", "it": "Итальянский", "en": "Английский", "fr": "Французский",
           "es": "Испанский", "de": "Немецкий"}


def exercise(browser, code, name):
    context = browser.new_context(viewport={"width": 360, "height": 740}, has_touch=True, is_mobile=True)
    p = context.new_page()
    p.set_default_timeout(6500)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    p.add_init_script('Object.defineProperty(window,"speechSynthesis",{value:undefined})')
    def label(value):
        return p.get_by_text(value, exact=True).first
    try:
        p.goto(BASE)
        label("14–17").click()
        p.locator(".checks button").first.click()
        label("Поехали").click()
        if code != "en":
            label(name).click()
        with p.expect_response(lambda r: "/api/stories/" in r.url) as received:
            label("Пропустить").click()
        story = received.value.json()
        assert story["id"].startswith(code + "-")
        lines = story["lines"]
        spoken = next(row["text"] for row in lines if row["speaker"] == "npc")
        i = 0
        while i < len(lines):
            if lines[i]["speaker"] == "npc":
                if story.get("practice"):
                    task = story["practice"]
                    right = next(op["text"] for op in task["options"] if op["id"] == task["answer"])
                    wrong = next(op["text"] for op in task["options"] if op["id"] != task["answer"])
                    label(wrong).click()
                    label(task["hint"]).wait_for()
                    label(right).click()
                    label("Дальше").click()
                else:
                    label("Повторить позже").click()
                if i+1 < len(lines) and lines[i+1]["speaker"] == "mascot":
                    i += 1
            else:
                label("Дальше").click()
            i += 1
        p.locator("fieldset").get_by_text(spoken, exact=True).click()
        label("Проверить").click()
        label("Сцена пройдена").wait_for()
        assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        token = p.evaluate('localStorage.getItem("yappo_token")')
        me = p.request.get(BASE+"/api/me", headers={"Authorization": "Bearer "+token}).json()
        assert me["language"] == code and me["xp"] > 0 and not me["consent_voice"]
        with p.expect_response(lambda r: "/api/lessons/" in r.url) as received:
            label("Дальше по тропе").click()
        lesson = received.value.json()
        translations = {}
        for step in lesson["steps"]:
            if step["type"] == "vocab":
                translations[f'Что значит «{step["word"]}»?'] = step["translation"]
                label(step["word"]).wait_for()
                label("Запомнил").click()
            else:
                assert step["type"] == "choice"
                right = step["options"][step["answer"]]
                translations[step["prompt"]] = right
                p.locator("button.choice-btn").filter(has_text=right).first.click()
                label("Проверить").click()
                label("Дальше").click()
        p.locator("fieldset").first.wait_for()
        for question in p.locator("fieldset").all():
            prompt = question.locator("legend").inner_text()
            question.get_by_text(translations[prompt], exact=True).click()
        if code == "zh":
            p.route("**/api/lessons/*/complete", lambda r: r.abort(), times=1)
            label("Проверить").click()
            p.get_by_role("alert").filter(has_text="Нет связи").wait_for()
        label("Проверить").click()
        label("Урок пройден").wait_for()
        fresh = p.request.get(BASE+"/api/me", headers={"Authorization": "Bearer "+token}).json()
        assert fresh["usage"]["lessons"] == 1 and fresh["xp"] > me["xp"]
        if code == "it":
            p.route("**/api/me", lambda r: r.fulfill(status=503, json={"detail":"Нет связи"}))
            p.reload()
            label("Ещё раз").wait_for()
            assert p.evaluate('localStorage.getItem("yappo_token")') == token
            p.unroute("**/api/me")
            label("Ещё раз").click()
            label("Запомнил").wait_for()
        assert not errors, errors
        print(code, "OK", flush=True)
    except Exception:
        print(p.locator("body").inner_text()[:600], errors)
        raise
    finally:
        context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for code, name in COURSES.items():
            exercise(browser, code, name)
        browser.close()
