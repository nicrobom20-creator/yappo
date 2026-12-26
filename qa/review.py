"""Loopback demo only: real review endpoints with one interrupted request each."""
import os
from pathlib import Path
from shutil import which
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + str(int(os.getenv("YAPPO_QA_PORT", "3033")))


def run(browser, mode):
    p = browser.new_page(viewport={"width": 320, "height": 530},
                         is_mobile=True, has_touch=True, reduced_motion="reduce")
    p.set_default_timeout(9000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*", lambda r: r.fulfill(status=503, body=""))
    p.add_init_script('Object.defineProperty(window, "speechSynthesis", {value:undefined})')
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid4().hex}).json()["token"]
    auth = {"Authorization": "Bearer " + token}

    def post(path, payload):
        result = p.request.post(BASE + "/api/" + path, data=payload, headers=auth)
        assert result.ok, (path, result.status)

    post("onboarding", dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC",
                            consent_voice=False, age_band="teen", consent_terms=True))
    post("words", dict(front="Could I have a window seat, please?", back="Можно место у окна, пожалуйста?"))
    post("mistakes", dict(phrase="Tea, please.", translation="Чай, пожалуйста.", ok=False))
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}");localStorage.setItem("yappo_style","{mode}")')

    def hit(label):
        p.get_by_text(label, exact=True).first.click()

    def screen(name, fit=True):
        p.evaluate("document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if fit:
            assert p.evaluate("document.documentElement.scrollHeight <= innerHeight+2"), (mode, name)
        if mode == "minimal":
            assert not p.locator(".review-friend,.recall-guide").count()
        elif name != "mistake":
            expect(p.locator(".review-friend,.recall-guide > .rig")).to_be_visible()
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder) / (mode + "-" + name + ".png")))

    p.goto(BASE + "/words")
    p.get_by_role("button", name="Послушать", exact=False).click()
    p.get_by_text("Озвучка недоступна", exact=False).wait_for()
    hit("Показать перевод")
    screen("grades", fit=False)
    p.route("**/api/words/*/grade", lambda r: r.abort(), times=1)
    p.get_by_role("button", name="Снова в конце").click()
    p.get_by_text("Оценка не подтверждена", exact=False).wait_for()
    p.get_by_role("button", name="Снова в конце").click()
    hit("Показать перевод")
    screen("repeat")
    p.get_by_role("button", name="Знаю", exact=False).click()
    p.get_by_text("На сегодня всё!").wait_for()

    p.route("**/api/mistakes", lambda r: r.abort(), times=1)
    p.goto(BASE + "/mistakes")
    hit("Загрузить ещё раз")
    hit("Показать перевод")
    screen("mistake")
    p.route("**/api/mistakes/grade", lambda r: r.abort(), times=1)
    hit("Помню")
    p.get_by_role("alert").wait_for()
    expect(p.get_by_text("Чай, пожалуйста.")).to_be_visible()
    hit("Помню")
    p.get_by_text("Все фразы повторены").wait_for()
    assert p.request.get(BASE + "/api/mistakes", headers=auth).json()["items"] == []

    p.goto(BASE + "/daily")
    for i in range(3):
        option = p.locator(".daily-choice").first
        option.click()
        expect(option).to_have_attribute("aria-pressed", "true")
        screen("daily-" + str(i), fit=False)  # real, variable-length daily dialogue
        hit("Дальше")
    bank = p.locator(".review-bank .choice-btn")
    bank.first.wait_for()
    for part in bank.all():
        part.click()
    p.locator(".review-built button").first.click()
    expect(p.get_by_text("Проверить", exact=True)).to_be_disabled()
    bank.first.click()
    screen("build", fit=False)
    p.route("**/api/daily/complete", lambda r: r.abort(), times=1)
    hit("Проверить")
    p.get_by_role("alert").wait_for()
    expect(p.locator(".review-built button")).to_have_count(bank.count())
    with p.expect_response("**/api/daily/complete") as done:
        hit("Повторить отправку")
    assert len(done.value.json()["review"]) == 4
    expect(p.locator(".review-results article")).to_have_count(4)
    hit("Пройти ещё раз")
    p.locator(".daily-choice").first.wait_for()
    assert p.evaluate("scrollY == 0")
    if mode == "minimal":
        # A new calendar day requires a fresh snapshot instead of retrying old answers.
        for _ in range(3):
            p.locator(".daily-choice").first.click()
            hit("Дальше")
        bank.first.wait_for()
        for part in bank.all():
            part.click()
        p.route("**/api/daily/complete", lambda r: r.fulfill(status=409, json={"detail": "Обнови тренировку"}), times=1)
        hit("Проверить")
        hit("Обновить тренировку")
        p.locator(".daily-choice").first.wait_for()
        expect(p.get_by_text("Дальше", exact=True)).to_be_disabled()
    assert not errors, errors
    p.close()
    print("PASS", mode, "word scheduling, mistake recovery, daily retry and restart", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for appearance in ("minimal", "world"):
            run(browser, appearance)
        browser.close()
