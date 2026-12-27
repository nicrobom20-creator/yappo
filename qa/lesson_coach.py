"""Lesson feedback and replay on loopback. Only simulated TTS and ASR."""
import os
from pathlib import Path
from shutil import which
from urllib.parse import urlparse, parse_qs
import uuid

from playwright.sync_api import sync_playwright, expect
from voice import BASE, tone


def run(browser):
    full = {"width": 390, "height": 844}
    p = browser.new_page(viewport=full, is_mobile=True, has_touch=True)
    p.set_default_timeout(6000)
    errors, requests = [], []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.route("https://*/**", lambda r: r.abort())
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id": uuid.uuid4().hex}).json()["token"]
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=True,
                age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers={"Authorization": "Bearer " + token}).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.add_init_script("""
        if (!localStorage.getItem('yappo_style')) localStorage.setItem('yappo_style','minimal');
        window.loops = [];
        window.effectContexts = [];
        const oscillator = AudioContext.prototype.createOscillator;
        AudioContext.prototype.createOscillator = function() {
            effectContexts.push(this);
            return oscillator.call(this);
        };
        const play = AudioBufferSourceNode.prototype.start;
        AudioBufferSourceNode.prototype.start = function(...args) {
            if (this.loop) loops.push(this);
            return play.apply(this, args);
        };
        Object.defineProperty(window, 'speechSynthesis', {value:undefined});
        window.SpeechRecognition = class {
          start() {
            this.onstart?.();
            if (window.holdRecording) return;
            setTimeout(() => {
              this.onresult?.({results:[[{transcript:window.testTranscript || 'A coffee go, please.'}]]});
              this.onend?.();
            }, 200);
          }
          stop() { if (!window.holdRecording) this.onend?.(); }
        };
    """)
    sound = tone(1)
    pending = []
    sentence = "A coffee, please."

    def audio(route):
        phrase = parse_qs(urlparse(route.request.url).query)["text"][0]
        requests.append(phrase)
        if phrase == "Coffee":
            pending.append(route)
        elif phrase == sentence:
            route.fulfill(status=503)
        else:
            route.fulfill(content_type="audio/wav", body=sound)

    p.route("**/api/tts*", audio)
    p.route("**/api/mistakes", lambda route: route.fulfill(json={}))
    speak = dict(type="speak", phrase="A coffee to go, please.", translation="Кофе с собой, пожалуйста.")
    lesson = dict(id="en-example", title="В кафе", language="en", city="london", xp=20, tts="en-GB", steps=[
        dict(type="vocab", word="Hello", translation="Привет"),
        dict(type="dictate", phrase=sentence, translation="Кофе, пожалуйста."),
        speak,
        dict(type="vocab", word="Tea", translation="Чай"),
    ])
    url = BASE + "/trial/en-example"
    p.route("**/api/lessons/en-example", lambda route: route.fulfill(json=lesson))

    def screen(name):
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(350)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder)/(name + ".png")))

    def click(name):
        p.get_by_role("button", name=name, exact=True).click()

    def fits(selector):
        box = p.locator(selector).bounding_box()
        assert box and 0 <= box["x"] and box["x"] + box["width"] <= p.viewport_size["width"] + 1, (selector, box)
        assert 0 <= box["y"] and box["y"] + box["height"] <= p.viewport_size["height"] + 1, (selector, box)

    p.goto(url)
    expect(p.locator(".replay-playing")).to_be_visible()
    for _ in range(2):
        expect(p.locator(".replay-idle")).to_be_visible()
        click("Послушать медленнее")
        expect(p.locator(".replay-playing")).to_be_visible()
    assert requests.count("Hello") == 1, requests
    click("Ввести с клавиатуры")
    field = p.get_by_label("Ваш перевод")
    field.fill("Hi")
    field.press("Enter")
    expect(p.locator(".learn-feedback.is-right")).to_contain_text("Hello")
    expect(p.locator(".lesson-actor.rig-celebrate")).to_be_visible()
    p.wait_for_function("() => loops.length === 1 && loops[0].context.state === 'running'")
    screen("alternative")
    click("Дальше")
    expect(p.locator(".audio-help")).to_be_visible()
    expect(p.locator(".learn-bubble")).not_to_contain_text(sentence)
    screen("offline")
    click("Показать фразу")
    expect(p.locator(".audio-help")).to_contain_text(sentence)
    dictation = p.get_by_label("Запись на слух")
    dictation.fill("A tea, please")
    click("Проверить")
    expect(p.locator(".learn-feedback mark")).to_have_text("coffee")
    expect(p.locator(".lesson-actor.rig-sad")).to_be_visible()
    assert not p.locator(".lesson-actor").evaluate("e => e.getAnimations({subtree:true}).length")
    screen("dictation")
    click("Ещё раз")
    expect(dictation).to_have_value("A tea, please")
    dictation.fill("a coffee please")
    dictation.press("Enter")
    expect(p.locator(".learn-feedback.is-right")).to_be_visible()
    click("Дальше")
    p.set_viewport_size({"width": 320, "height": 530})
    p.evaluate("window.holdRecording = true")
    expect(p.locator(".speak-mic")).to_have_text("Говорить")
    p.evaluate("window.beforeMic = effectContexts.at(-1)")
    click("Говорить")
    expect(p.locator(".speak-foot")).to_contain_text("Запись")
    expect(p.locator(".speak-mic")).to_have_text("Стоп")
    p.wait_for_function("() => loops[0].context.state === 'suspended'")
    fits(".speak-mic")
    fits(".speak-later")
    screen("recording")
    click("Отменить запись")
    expect(p.locator(".speak-foot")).to_contain_text("Запись отменена")
    expect(p.locator(".speak-parrot.rig-sad")).to_have_count(0)
    p.wait_for_function("() => loops.length === 1 && loops[0].context.state === 'running'")
    click("Говорить")
    click("Остановить запись")
    expect(p.locator(".speak-foot")).to_contain_text("Распознаю")
    assert p.evaluate("loops[0].context.state === 'suspended'")
    expect(p.locator(".speak-mic")).to_be_disabled()
    click("Отменить распознавание")
    p.evaluate("window.holdRecording = false")
    click("Говорить")
    expect(p.locator(".say-word")).to_have_text("to")
    expect(p.locator(".speak-parrot.rig-sad")).to_be_visible()
    assert p.evaluate("beforeMic && beforeMic.state !== 'closed' && effectContexts.at(-1) === beforeMic")
    expect(p.locator(".speak-words .is-good")).to_have_count(4)
    fits(".speak-mic")
    fits(".speak-later")
    p.set_viewport_size(full)
    screen("word")
    fits(".speak-mic")
    p.locator(".say-word").click()
    expect(p.locator(".speak-foot")).to_contain_text("Слушайте образец")
    assert requests[-1] == "to", requests
    p.evaluate("window.testTranscript='A coffee to go, please.'")
    click("Говорить")
    expect(p.locator(".learn-bubble")).to_contain_text("Tea")
    lesson.update(language="fr", tts="fr-FR", steps=[dict(type="vocab", word="café", translation="Кофе")])
    p.reload()
    click("Ввести с клавиатуры")
    field.fill("cafe")
    click("Вернуться к заданию")
    click("Ввести с клавиатуры")
    expect(field).to_have_value("cafe")
    field.press("Enter")
    expect(p.locator(".learn-feedback mark")).to_have_text("é")
    screen("accent")
    click("Ещё раз")
    expect(field).to_have_value("cafe")
    p.set_viewport_size({"width": 360, "height": 430})
    field.evaluate("el=>el.setSelectionRange(3,4)")
    click("é")
    expect(field).to_have_value("café")
    screen("keyboard")
    fits(".write-answer")
    fits(".write-toggle")
    fits(".learn-actions .nw-go")
    p.set_viewport_size({"width": 320, "height": 295})
    screen("keyboard-compact")
    fits(".write-answer")
    fits(".write-toggle")
    fits(".learn-actions .nw-go")
    p.set_viewport_size(full)
    screen("letters")
    click("Проверить")
    expect(p.locator(".learn-feedback.is-right")).to_be_visible()
    p.evaluate("localStorage.setItem('yappo_style','world')")
    lesson.update(language="en", tts="en-GB", steps=[speak])
    p.set_viewport_size({"width": 360, "height": 640})
    p.reload()
    click("Говорить")
    expect(p.locator(".say-word")).to_have_text("to")
    screen("world-small")
    fits(".speak-later")
    fits(".speak-mic")
    p.set_viewport_size(full)
    screen("world")
    # Advance while the next clip is downloading. Prefetching the third
    # clip must not interrupt playback of the second, even on a slow link.
    lesson.update(steps=[dict(type="vocab", word=word, translation=ru) for word, ru in
                         [("Hello", "Привет"), ("Coffee", "Кофе"), ("Tea", "Чай")]])
    with p.expect_request("**/api/tts?text=Coffee*"):
        p.reload()
    with p.expect_request("**/api/tts?text=Tea*"):
        click("Запомнил")
    assert len(pending) == 1
    pending[0].fulfill(content_type="audio/wav", body=sound)
    expect(p.locator(".replay-playing")).to_be_visible()
    expect(p.locator(".learn-bubble")).to_contain_text("Coffee")
    assert not errors, errors
    print("PASS speech coaching, 1 request for 3 plays, unavailable audio, translation, dictation and accents")


with sync_playwright() as pw:
    with pw.chromium.launch(executable_path=which("chromium") or which("google-chrome"),
                            args=["--autoplay-policy=no-user-gesture-required"]) as browser:
        run(browser)
