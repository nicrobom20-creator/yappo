"""A disposable local teen account. No real microphone, external providers or billing."""
from shutil import which
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from voice import BASE, tone

# A controllable Web Speech implementation. The separate voice journey covers
# Chromium's MediaRecorder and the Telegram upload path.
RECOGNIZER = """
window.starts = 0;
window.cancels = 0;
window.SpeechRecognition = class {
    start() {
        window.starts++;
        window.rec = this;
        setTimeout(() => {
            if (window.deny) this.onerror?.({error: "not-allowed"});
            else this.onstart?.();
        }, 12);
    }
    abort() { window.cancels++; }
    stop() {
        setTimeout(() => {
            const row = [{ transcript:"a tea, please." }];
            row.isFinal = true;
            this.onresult?.({results:[row]});
            this.onend?.();
        }, 850);
    }
};
"""


def run(browser, style):
    p = browser.new_page(viewport={"width":320,"height":530}, is_mobile=True,has_touch=True)
    p.set_default_timeout(7000)
    errors, posts, art = [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: art.append(r.url) if "/journey/" in r.url else None)
    p.route("https://*/**", lambda r:r.abort())
    p.route("**/api/tts*",lambda r:r.fulfill(body=tone(1), content_type="audio/wav"))
    token = p.request.post(BASE + "/api/auth/demo", data={"device_id":uuid4().hex}).json()["token"]
    auth = {"Authorization":"Bearer " + token}
    data = dict(language="en",mascot="parrot",daily_goal=10,timezone="UTC",consent_voice=False,
                age_band="teen",consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token","{token}");localStorage.setItem("yappo_style","{style}")')
    p.add_init_script(RECOGNIZER)

    def large_wallet(route):
        info = route.fetch().json()
        info.update(coins=1000000, streak=365)
        route.fulfill(json=info)

    def chat(route):
        data = route.request.post_data_json
        posts.append(data)
        if data["text"] == "offline":
            route.abort()
        elif data["text"] == "quota":
            route.fulfill(status=429, json={"detail":{"code":"limit","message":"Лимит на сегодня"}})
        else:
            route.continue_()  # local-only tutor on this account

    p.route("**/api/me", large_wallet)
    p.route("**/api/chat", chat)
    p.route("**/api/path", lambda r:r.abort(), times=1)
    p.goto(BASE + "/")
    p.get_by_text("Попробовать ещё раз", exact=True).click()
    p.locator(".nw-city").wait_for()
    p.evaluate("document.fonts.ready")
    assert p.locator(".nw-top").evaluate("el=>el.scrollWidth <= el.clientWidth")
    expect(p.locator(".flat-tab")).to_have_count(5)
    assert p.locator(".flat-tab").evaluate_all("""xs => xs.every(x=>x.offsetHeight>=44 &&
        x.offsetWidth>=44 && x.scrollWidth<=x.clientWidth)""")
    if style == "world":
        expect(p.locator(".city-air")).to_be_visible()
        assert p.locator(".city-air").evaluate("el=>el.getAnimations({subtree:true}).length>0")
        expect(p.locator(".upcoming-0 img")).to_have_attribute("src","/journey/map-book.webp")
        p.emulate_media(reduced_motion="reduce")
        expect(p.locator(".city-air")).to_have_count(0)
        p.emulate_media(reduced_motion="no-preference")
        expect(p.locator(".city-air")).to_be_visible()
    else:
        expect(p.locator(".city-air,.journey-path,.nw-bg")).to_have_count(0)
        assert not any("street.webp" in a or "map-" in a for a in art)

    def button(name):
        return p.get_by_role("button", name=name, exact=True)

    def visible(selector):
        assert p.locator(selector).evaluate("""el=>{
          const r = el.getBoundingClientRect();
          return r.top >= 0 && r.bottom <= document.querySelector('.flat-nav').getBoundingClientRect().top
            && r.height>=44 && r.left>=0 && r.right<=innerWidth &&
            el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }"""), (selector,p.viewport_size)

    p.route("**/api/scenes",lambda r:r.fulfill(status=503,json={}),times=1)
    p.get_by_role("link",name="Разговор").click()
    button("Попробовать ещё раз").click()
    mic = button("Микрофон")
    field = p.get_by_label("Твой ответ")
    mic.wait_for()
    expect(p.locator(".topic")).to_contain_text("Свободная тема")
    p.evaluate("document.fonts.ready")
    for w,h in [(390,844),(430,932),(360,640),(320,530)]:
        p.set_viewport_size({"width":w,"height":h})
        p.wait_for_function("""([w,h]) => innerWidth === w && innerHeight === h &&
            Math.abs(document.querySelector('.dialogue').offsetHeight - h) <= 1""", arg=[w,h])
        for item in [".compose button",".dictate",".dial",".dialogue-tools button"]:
            visible(item)
    mic.click()
    button("Продолжить текстом").click()
    mic.click()
    button("Разрешить обработку голоса").click()
    expect(p.locator(".draft-status")).to_contain_text("чтобы начать запись")
    assert p.evaluate("starts") == 0
    field.fill("Hello,")
    p.evaluate("window.deny = true")
    mic.click()
    expect(p.locator(".draft-status")).to_contain_text("доступ")
    p.evaluate("window.deny = false")
    mic.click()
    p.get_by_text("Стоп ·").click()
    button("Отменить").click()
    p.wait_for_timeout(920)
    expect(field).to_have_value("Hello,")
    mic.click()
    p.get_by_text("Стоп ·").wait_for()
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    expect(mic).to_be_visible()
    expect(field).to_have_value("Hello,")
    mic.click()
    p.get_by_text("Стоп ·").click()
    expect(field).to_have_value("Hello, a tea, please.")
    assert not posts
    p.locator(".topic").click()
    p.locator("dialog[open] [aria-pressed=false]").first.click()
    expect(field).to_have_value("")
    p.locator(".topic").click()
    p.locator("dialog[open] [aria-pressed=false]").first.click()
    expect(field).to_have_value("Hello, a tea, please.")
    p.get_by_label("Что тренируем").select_option("words")
    button("Подсказка").click()
    expect(p.locator(".coaching")).to_be_visible()
    expect(p.locator(".theirs")).to_have_count(1)
    assert posts[-1]["hint_only"] and posts[-1]["focus"] == "words"
    with p.expect_response("**/api/chat") as reply:
        button("Отправить").dblclick()
    assert reply.value.ok and len(posts)==2 and posts[-1]["text"] == "Hello, a tea, please."
    expect(p.locator(".theirs")).to_have_count(2)
    expect(field).to_have_value("")
    for failed in ["offline","quota"]:
        field.fill(failed)
        field.press("Enter")
        expect(p.locator(".draft-status")).to_be_visible()
        expect(field).to_have_value(failed)
        assert "/chat?" in p.url
    field.fill("My unsent response")
    p.get_by_role("link",name="Звонок").click()
    p.wait_for_url("**/call?scene=free")
    p.locator(".voice-room").wait_for()
    p.go_back()
    expect(field).to_have_value("My unsent response")
    expect(p.locator(".theirs")).to_have_count(2)
    mic.click()
    p.get_by_text("Стоп ·").wait_for()
    before = p.evaluate("cancels")
    p.get_by_role("link",name="Мир").click()
    p.locator(".nw-city").wait_for()
    assert p.evaluate("cancels") > before
    p.get_by_role("link",name="Разговор").click()
    expect(field).to_have_value("My unsent response")
    p.reload()
    expect(field).to_have_value("")
    assert not errors, errors
    p.close()
    print("PASS",style,"map retry, motion, tabs, consent, editable dictation, cancellation, draft, chat and quota")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for style in ["world","minimal"]:
            run(browser,style)
        browser.close()
