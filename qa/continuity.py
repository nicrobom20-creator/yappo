"""A slow reply, switching between tabs, and first launch in a short WebView."""
from shutil import which
from playwright.sync_api import sync_playwright,expect
from voice import BASE, onboard


def onboarding(browser):
    p=browser.new_page(viewport={"width":320,"height":620},is_mobile=True,has_touch=True)
    p.route("https://*/**", lambda r:r.abort())
    p.set_default_timeout(6500)
    p.goto(BASE)
    p.locator(".age-screen").wait_for()
    p.evaluate("document.documentElement.style.setProperty('--tg-viewport-stable-height','567px')")
    p.get_by_text("до 14",exact=True).click()
    start = p.get_by_text("Поехали",exact=True)
    p.get_by_text("Принимаю",exact=False).first.click(position={"x":12,"y":8})
    expect(p.locator("#agree-termsOk")).to_have_attribute("aria-pressed","true")
    expect(start).to_be_disabled()
    expect(p.locator("#agree-parentOk")).to_have_attribute("aria-pressed","false")
    p.get_by_text("14–17", exact=True).tap()
    expect(start).to_be_enabled()
    start.tap()
    expect(p.locator(".welcome-steps")).to_have_css("min-height","567px")
    p.get_by_text("Минимализм",exact=True).tap()
    p.get_by_text("Китайский",exact=True).tap()
    p.get_by_text("Выбрать цель, уровень и время",exact=True).tap()
    p.get_by_label("На шаг назад").tap()
    expect(p.locator(".language-item").filter(has_text="Китайский")).to_contain_text("Основной")
    p.get_by_label("На шаг назад").tap()
    for key in ["voiceOk","remindersOk"]:
        expect(p.locator("#agree-"+key)).to_have_attribute("aria-pressed","false")
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.close()
    print("PASS first launch, Telegram height, back navigation, language selection and optional consents")


def conversation(browser):
    p=browser.new_page(viewport={"width":375,"height":720},is_mobile=True,has_touch=True)
    p.route("https://*/**",lambda r:r.abort())
    p.route("**/api/tts*",lambda r:r.abort())
    p.set_default_timeout(7000)
    waiting=[]
    p.route("**/api/chat",lambda route:waiting.append(route))
    onboard(p)
    p.goto(BASE+"/chat?scene=practice-gate")
    text = p.get_by_label("Твой ответ")
    text.fill("Where is gate five?")
    with p.expect_request("**/api/chat"):
        text.press("Enter")
    expect(p.locator(".waiting")).to_be_visible()
    p.get_by_role("link",name="Профиль").click()
    p.locator(".journey-profile").wait_for()
    p.get_by_role("link",name="Разговор").click()
    expect(p.locator(".waiting")).to_be_visible()
    expect(p.get_by_label("Отправить",exact=True)).to_be_disabled()
    p.get_by_role("link",name="Мир").click()
    p.locator(".nw-city").wait_for()
    assert len(waiting)==1
    waiting[0].fulfill(json={"reply":"Just around the corner.", "source":"demo","hint_ru":"","correction":None})
    p.get_by_role("link",name="Разговор").click()
    expect(p.locator(".theirs")).to_have_count(2)
    expect(p.locator(".theirs").last).to_contain_text("Just around the corner.")
    expect(text).to_have_value("")
    text.fill("Thank you!")
    p.locator(".dial").tap()
    expect(p.locator(".voice-replay")).to_contain_text("Just around the corner.")
    expect(p.locator("#call-line")).to_have_value("")
    p.locator("#call-line").fill("Which way?")
    with p.expect_request("**/api/call") as sent:
        p.get_by_text("Ответить",exact=True).tap()
    payload = sent.value.post_data_json
    assert payload["history"][-2:] == [
        {"role":"user","text":"Where is gate five?"},
        {"role":"assistant","text":"Just around the corner."},
    ]
    assert payload["text"]=="Which way?" and "Thank you!" not in str(payload)
    expect(p.locator(".voice-heard").filter(has_text="Which way?")).to_be_visible()
    reply = p.locator(".voice-replay").inner_text().strip()
    p.get_by_text("Завершить разговор", exact=True).tap()
    p.get_by_text("К диалогам",exact=True).tap()
    expect(p.locator(".theirs")).to_have_count(3)
    expect(p.locator(".theirs").last).to_contain_text(reply)
    expect(text).to_have_value("Thank you!")
    p.locator(".topic").click()
    p.locator(".restart-topic").click()
    expect(p.locator(".theirs")).to_have_count(1)
    expect(text).to_have_value("Thank you!")
    # A slow text request and the bottom bar shortcut must not fork a thread.
    with p.expect_request("**/api/chat"):
        text.press("Enter")
    p.get_by_role("link",name="Звонок").click()
    p.wait_for_url("**/call?scene=practice-gate")
    expect(p.locator(".voice-mic")).to_be_disabled()
    expect(p.locator("#call-line")).to_be_disabled()
    assert len(waiting)==2
    waiting[1].fulfill(json={"reply":"Have a good flight!", "source":"demo","hint_ru":"","correction":None})
    expect(p.locator(".voice-replay")).to_contain_text("Have a good flight!")
    expect(p.locator(".voice-mic")).to_be_enabled()
    expect(p.locator("#call-line")).to_be_enabled()
    p.locator("#call-line").fill("Private call draft")
    p.get_by_label("Назад в разговор").click()
    text.fill("Is it on time?")
    with p.expect_request("**/api/chat"):
        text.press("Enter")
    p.get_by_role("link",name="Звонок").click()
    expect(p.locator(".voice-mic")).to_be_disabled()
    assert len(waiting)==3
    waiting[2].abort()
    expect(p.locator("#call-line")).to_have_value("Private call draft")
    p.get_by_text("К черновику в чате",exact=True).click()
    expect(text).to_have_value("Is it on time?")
    expect(p.locator(".theirs")).to_have_count(2)
    assert len(waiting)==3
    p.close()
    print("PASS delayed response, one conversation across chat and calls, draft stays private, no duplicate send")


if __name__=="__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        conversation(browser)
        onboarding(browser)
        browser.close()
