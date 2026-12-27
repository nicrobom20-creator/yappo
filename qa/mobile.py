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
    p.route("https://*/**", lambda r: r.abort())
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
            label("Начать с основ").click()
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
                    if code == "en":
                        label(wrong).wait_for()
                        assert not p.locator(".cafe-original").count()  # No microphone consent.
                        assert not p.locator(".coffee-serving").count()
                        p.wait_for_function("""() => !document.querySelector('.story-dialog').getAnimations().length""")
                        assert p.evaluate("""() => window.counterFrames.length > 0 &&
                          window.counterFrames.every(([gap,width]) => Math.abs(gap) < 10 && width >= 355)""")
                        before = p.locator(".story-avatar").bounding_box()
                    label(wrong).click()
                    p.get_by_role("status").filter(has_text=task["hint"]).wait_for()
                    if code == "en":
                        assert p.locator(".coffee-serving.cup img").get_attribute("src") == "/journey/for-here.webp"
                        assert p.locator(".cafe-question h2").inner_text() == "I'll bring it to your table."
                        assert not p.locator(".cafe-question .choice-bad").count()
                        after = p.locator(".story-avatar").bounding_box()
                        assert abs(after["y"] - before["y"]) < 1 and after["height"] == before["height"]
                        p.set_viewport_size({"width": 320, "height": 530})
                        assert p.locator(".cafe-foot").evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
                        p.set_viewport_size({"width": 360, "height": 740})
                    label(right).click()
                    if code == "en":
                        assert p.locator(".coffee-serving.takeaway img").get_attribute("src") == "/journey/to-go.webp"
                        assert p.locator(".cafe-question h2").inner_text() == "Here's your coffee to go."
                        assert not p.locator(".coffee-serving.cup").count()
                    label("Дальше").click()
                else:
                    label("Повторить позже").click()
                if i+1 < len(lines) and lines[i+1]["speaker"] == "mascot":
                    i += 1
            else:
                if i == 0 and code == "en":
                    label("Начать диалог").wait_for()
                    p.evaluate("""() => {
                      window.counterFrames = [];
                      const counter = document.querySelector('.london-counter');
                      const dialog = document.querySelector('.story-dialog');
                      function sample() {
                        const {width, bottom} = counter.getBoundingClientRect();
                        window.counterFrames.push([bottom-dialog.getBoundingClientRect().top, width]);
                        if (document.querySelector('.coffee-opening') || dialog.getAnimations().length)
                          requestAnimationFrame(sample);
                      }
                      requestAnimationFrame(sample);
                    }""")
                    label("Начать диалог").click()
                else:
                    label("Дальше").click()
            i += 1
        p.locator("fieldset").get_by_text(spoken, exact=True).click()
        label("Проверить").click()
        label("Сцена пройдена").wait_for()
        if code == "en":
            p.set_viewport_size({"width": 320, "height": 530})
            assert label("Дальше по тропе").evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
            p.set_viewport_size({"width": 360, "height": 740})
        assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        token = p.evaluate('localStorage.getItem("yappo_token")')
        me = p.request.get(BASE+"/api/me", headers={"Authorization": "Bearer "+token}).json()
        assert me["language"] == code and me["xp"] > 0 and not me["consent_voice"]
        assert me["usage"]["study_today"]["stories"] == 1
        assert me["usage"]["study_today"]["lessons"] == 0
        with p.expect_response(lambda r: "/api/lessons/" in r.url) as received:
            label("Дальше по тропе").click()
        lesson = received.value.json()
        translations = {}
        for step in lesson["steps"]:
            if step["type"] == "vocab":
                translations[f'Что значит «{step["word"]}»?'] = step["translation"]
                label(step["word"]).wait_for()
                task = step["context"]
                if "pictures" in task:
                    assert p.locator(".learn-pictures img").count() == 2
                    p.locator(".learn-pictures img").evaluate_all("imgs => Promise.all(imgs.map(img => img.decode()))")
                if code == "en" and len(translations) == 1:
                    label(task["options"][1-task["answer"]]).click()
                    label(task["explanation"]).wait_for()
                    label("Ещё раз").click()
                    assert not label("Дальше").is_visible()
                label(task["options"][task["answer"]]).click()
                if code == "en":
                    p.set_viewport_size({"width": 320, "height": 530})
                    assert label("Дальше").evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
                    p.set_viewport_size({"width": 360, "height": 740})
                label("Дальше").click()
            else:
                assert step["type"] == "choice"
                right = step["options"][step["answer"]]
                translations[step["prompt"]] = right
                p.locator("button.choice-btn").filter(has_text=right).first.click()
                label("Проверить").click()
                label("Дальше").click()
        label("Проверка понимания").wait_for()
        question = p.locator("fieldset")
        missed = None
        while True:
            prompt = question.locator("legend").inner_text()
            right = translations[prompt]
            if code == "en" and missed is None:
                missed = prompt
                question.locator("button").filter(has_not_text=right).first.click()
            else:
                question.get_by_text(right, exact=True).click()
            if label("Проверить").is_visible():
                break
            label("Дальше").click()
        if missed:
            label("Проверить").click()
            label("Ещё одна попытка").wait_for()
            assert question.locator("legend").inner_text() == missed
            question.get_by_text(translations[missed], exact=True).click()
            assert not label("Дальше").is_visible()
        if code == "zh":
            p.route("**/api/lessons/*/complete", lambda r: r.abort(), times=1)
            label("Проверить").click()
            p.get_by_role("alert").filter(has_text="Нет связи").wait_for()
        label("Проверить").click()
        label("Урок пройден").wait_for()
        fresh = p.request.get(BASE+"/api/me", headers={"Authorization": "Bearer "+token}).json()
        assert fresh["usage"]["lessons"] == 1 and fresh["xp"] > me["xp"]
        if code == "en":
            # The next lesson starts a real exchange, with a different
            # reaction for each drink and a retry without a new completion.
            label("Дальше по тропе").click()
            label("Tea or coffee?").wait_for()
            label("Tea, please.").click()
            label("Here's your tea.").wait_for()
            label("Ещё раз").click()
            label("Tea or coffee?").wait_for()
            label("Coffee, please.").click()
            label("One coffee. Anything else?").wait_for()
            assert not label("Ещё раз").is_visible()
            label("Дальше").click()
            label("Какой напиток просит друг?").wait_for()
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if code == "it":
            p.route("**/api/me", lambda r: r.fulfill(status=503, json={"detail":"Нет связи"}))
            p.reload()
            label("Ещё раз").wait_for()
            assert p.evaluate('localStorage.getItem("yappo_token")') == token
            p.unroute("**/api/me")
            label("Ещё раз").click()
            label("Показать перевод").wait_for()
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
