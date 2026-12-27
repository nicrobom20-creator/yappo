"""Both presentation modes on a disposable account. No external API or microphone."""
import os
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect
from voice import BASE, tone


def run(browser):
    p = browser.new_page(viewport={"width":390,"height":844}, is_mobile=True,has_touch=True)
    p.set_default_timeout(7000)
    errors, requests = [], []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*",lambda r: (requests.append(r.request), r.fulfill(body=tone(1), content_type="audio/wav"))[-1])
    p.add_init_script('localStorage.setItem("yappo_muted","1")')

    def hit(label):
        p.get_by_text(label, exact=True).first.click()

    def screen(name):
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(330)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if p.locator(".learning").count():
            bounds = p.locator(".learning .journey-header").bounding_box()
            assert abs(bounds["x"]) <= 1, (name,bounds)
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder)/(name+".png")))

    p.goto(BASE)
    hit("14–17")
    p.locator(".checks button").first.click()
    hit("Поехали")
    screen("chooseWorld")
    hit("Минимализм")
    expect(p.locator(".night.minimal")).to_be_visible()
    screen("choose")
    hit("Начать с основ")
    expect(p.locator(".coffee-welcome")).to_be_visible()
    expect(p.locator(".london-counter")).to_have_count(0)
    screen("simple")
    hit("Начать диалог")
    expect(p.locator(".cafe-question")).to_be_visible()
    screen("reply")
    hit("A coffee for here, please.")
    expect(p.locator(".cafe-question h2")).to_have_text("I'll bring it to your table.")
    hit("A coffee to go, please.")
    expect(p.locator(".cafe-question h2")).to_have_text("Here's your coffee to go.")
    expect(p.locator(".coffee-serving, .london-doorway")).to_have_count(0)
    assert not requests  # Muted practice should not request either voice.
    p.set_viewport_size({"width":320,"height":530})
    assert p.locator(".cafe-question .nw-go").evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
    p.set_viewport_size({"width":390,"height":844})
    p.reload()
    expect(p.locator(".minimal .coffee-welcome")).to_be_visible()
    p.get_by_label("На карту").first.click()
    expect(p.locator(".focus-path .here")).to_be_visible()
    screen("map")
    p.goto(BASE+"/settings")
    expect(p.locator(".voice-pick")).to_be_visible()
    screen("settings")
    hit("Американский")
    hit("1,1×")
    hit("Послушать пример")
    p.wait_for_function("() => document.querySelector('.voice-sample').innerText.includes('Остановить')")
    assert requests[-1].method == "POST" and requests[-1].post_data_json["lang"] == "en-US"
    assert requests[-1].post_data_json["voice"] == "female"
    hit("Мужской")
    hit("Британский")
    hit("Послушать пример")
    p.wait_for_function("() => document.querySelector('.voice-sample').innerText.includes('Остановить')")
    assert requests[-1].method == "POST" and requests[-1].post_data_json["lang"] == "en-GB"
    assert requests[-1].post_data_json["voice"] == "male"
    assert requests[-1].url.endswith("/api/tts?stream=1")
    p.reload()
    expect(p.get_by_role("button", name="Мужской", exact=True)).to_have_attribute("aria-pressed","true")
    p.set_viewport_size({"width":320,"height":530})
    p.wait_for_function("() => innerWidth === 320")
    p.evaluate("document.fonts.ready")
    assert p.locator(".speaker-choice button").evaluate_all(
        "bs=>bs.length===3 && bs.every(b=>b.scrollWidth<=b.clientWidth && b.offsetHeight>=44)")
    # A default device voice must never masquerade as the chosen preview.
    p.evaluate("""() => {
        window.systemReads=0;
        Object.defineProperty(window,"speechSynthesis",{value:{
            getVoices:()=>[{lang:"en-GB",localService:true}],
            speak:()=>window.systemReads++, cancel(){}
        }});
    }""")
    p.route("**/api/tts*",lambda r:r.fulfill(status=503,body=""),times=1)
    hit("Послушать пример")
    expect(p.get_by_text("Повторить попытку",exact=True)).to_be_visible()
    assert p.evaluate("systemReads") == 0
    p.set_viewport_size({"width":390,"height":844})
    steps = [
        dict(type="vocab", word="Hello",translation="Здравствуйте", example="Hello!"),
        dict(type="gap", prompt="My name ____ Anna.",ru="Меня зовут Анна.",options=["is","are","am","be"],answer=0),
        dict(type="build", prompt="Собери фразу",ru="Я бы хотел чай, пожалуйста",answer=["I'd like","a tea,","please."],extra=["coffee","water"]),
        dict(type="choice", prompt="Как сказать «спасибо»?",options=["Sorry","Hello","Thank you","Please"],answer=2),
    ]
    p.route("**/api/lessons/en-example",lambda r:r.fulfill(json=dict(id="en-example", title="В кафе",language="en",city="london",xp=20,tts="en-GB",steps=steps)))
    p.goto(BASE+"/trial/en-example")
    expect(p.locator(".learn-guide")).to_be_visible()
    screen("word")
    hit("Ввести с клавиатуры")
    p.get_by_label("Ваш перевод").fill("Goodbye")
    hit("Проверить")
    expect(p.locator(".learn-feedback")).to_contain_text("Hello")
    hit("Ещё раз")
    p.get_by_label("Ваш перевод").fill("Hello!")
    screen("type")
    p.get_by_label("Ваш перевод").press("Enter")
    expect(p.locator(".learn-feedback.is-right")).to_be_visible()
    hit("Дальше")
    hit("Ввести с клавиатуры")
    p.get_by_label("Пропущенное слово").fill("is")
    expect(p.locator(".learn-bubble")).to_contain_text("Меня зовут Анна.")
    screen("gap")
    hit("Проверить")
    expect(p.locator(".learn-feedback.is-right")).to_be_visible()
    hit("Дальше")
    hit("I'd like")
    screen("tokens")
    hit("I'd like")
    for word in steps[2]["answer"]:
        hit(word)
    hit("Проверить")
    hit("Дальше")
    hit("Thank you")
    screen("options")
    p.set_viewport_size({"width":320,"height":530})
    screen("small")
    assert p.locator(".learn-actions .nw-go").evaluate("el=>el.getBoundingClientRect().bottom<=innerHeight")
    hit("Проверить")
    expect(p.locator(".learn-feedback.is-right")).to_be_visible()
    p.goto(BASE+"/settings")
    hit("Мир Yappo")
    p.goto(BASE+"/story/en-1-story")
    expect(p.locator(".london-counter")).to_be_visible()
    assert not errors, errors
    print("PASS style selection, saved mode, story, course list, voices, keyboard, gap, tiles and return to World")


with sync_playwright() as pw:
    with pw.chromium.launch(executable_path=which("chromium") or which("google-chrome")) as browser:
        run(browser)
