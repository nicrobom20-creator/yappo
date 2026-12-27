"""Loopback only. Real trip, resumable answers, six-language cards and call recap."""
import os
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright
from demo_session import demo_token
from voice import BASE, tone


def run(browser):
    p = browser.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True, reduced_motion="reduce")
    p.set_default_timeout(12000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.route("https://*/**", lambda r: r.abort())
    p.route("**/api/tts*",lambda r:r.fulfill(content_type="audio/wav", body=tone(1)))
    token = demo_token(BASE)
    data = dict(language="en",mascot="parrot",daily_goal=10,timezone="UTC",consent_voice=True,
                placement_level="talk",age_band="teen",consent_terms=True)
    auth = {"Authorization":"Bearer "+token}
    assert p.request.post(BASE+"/api/onboarding",data=data,headers=auth).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')

    def hit(label):
        p.locator("button").filter(has_text=label).first.click()

    def screen(name):
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(350)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        assert p.evaluate("""() => [...(document.querySelector('dialog[open]') || document).querySelectorAll('button')].every(el => {
           const r=el.getBoundingClientRect();return !r.width || r.left>=-1 && r.right<=innerWidth+1 || el.closest('[aria-label=Сценарии]');
        })"""),name
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder)/(name+".png")))

    p.goto(BASE+"/")
    expect(p.locator(".map-passport")).to_contain_text("0/3")
    screen("PassportMap")
    for width, height in ((320,530), (375,667), (390,844)):
        p.set_viewport_size({"width":width,"height":height})
        assert p.locator(".map-passport").evaluate("""el => {
            const r = el.getBoundingClientRect();
            return r.bottom <= document.querySelector('.flat-nav').getBoundingClientRect().top &&
              el.contains(document.elementFromPoint(r.left + r.width/2, r.bottom-6));
        }"""), (width, height)
    p.locator(".map-passport").click()
    expect(p.locator(".passport-heading")).to_contain_text("0 из 3")
    p.set_viewport_size({"width":320,"height":530})
    assert p.locator(".trip-intro .nw-go").evaluate("el=>el.getBoundingClientRect().bottom<=innerHeight")
    p.set_viewport_size({"width":390,"height":844})
    p.get_by_label("На карту", exact=True).click()
    expect(p.locator(".map-passport")).to_be_visible()
    p.goto(BASE+"/profile")
    hit("Лондон · штампы 0 из 3")
    expect(p.locator(".passport-heading")).to_contain_text("0 из 3")
    p.get_by_label("В профиль",exact=True).click()
    hit("Дневник и рекомендации")
    hit("Начать поездку")
    expect(p.get_by_text("Поехали")).to_be_visible()
    screen("London")
    hit("Поехали")
    hit("Девятый")
    expect(p.get_by_text("Послушай или открой текст")).to_be_disabled()
    hit("Текст")
    expect(p.locator(".trip-quote")).to_contain_text("from five to nine")
    screen("Airport")
    hit("Мне сложно")
    hit("Текст")
    hit("К пятому")
    hit("Проверить")
    hit("Дальше")
    field = p.get_by_label("Пропущенное слово")
    field.fill("do")
    hit("Проверить")
    hit("Попробовать ещё раз")
    field.fill("does")
    hit("Проверить")
    hit("Дальше")
    p.reload()
    hit("Продолжить поездку")
    hit("When will it leave now?")
    hit("Проверить")
    expect(p.get_by_text("Остановка пройдена")).to_be_visible()
    expect(p.locator(".trip-stamped")).to_contain_text("Штамп 1 из 3")
    screen("Stamp")
    hit("Дальше")
    hit("Текст")
    hit("На красный")
    hit("Проверить")
    hit("Дальше")
    field.fill("ticket")
    hit("Проверить")
    hit("Дальше")
    hit("Does it stop at the station?")
    hit("Проверить")
    hit("Дальше")
    hit("Текст")
    hit("На третий")
    hit("Проверить")
    hit("Дальше")
    field.fill("key")
    hit("Проверить")
    hit("Дальше")
    hit("Would a late check-out be possible?")
    hit("Проверить")
    hit("Завершить поездку")
    expect(p.locator(".travel-passport .earned")).to_have_count(3)
    hit("Отель")
    hit("Показать фразу")
    prompt = p.locator(".passport-recall")
    hotel = ["What time is breakfast?", "Is breakfast included?", "Can I leave my luggage here?"]
    first = prompt.locator("strong").inner_text()
    assert first in hotel
    with p.expect_response("**/api/tts*") as audio:
        prompt.get_by_label("Послушать",exact=True).click()
    assert audio.value.ok
    hit("Ещё фраза")
    expect(prompt.locator("strong")).to_have_count(0)
    hit("Показать фразу")
    assert prompt.locator("strong").inner_text() == hotel[(hotel.index(first) + 1) % 3]
    screen("PassportPhrase")
    hit("Отель")
    screen("Passport")
    before = p.request.get(BASE+"/api/me",headers=auth).json()
    assert before["passport"] == {"stamps":3, "position":9}
    p.locator(".passport-reward").click()
    dialog = p.get_by_role("dialog",name="Примерка")
    expect(dialog.locator("h2")).to_have_text("Крылья Лондона")
    expect(dialog.locator("[data-piece=pin-london-trip]")).to_be_visible()
    screen("Wings")
    dialog.get_by_role("button", name="Надеть",exact=True).click()
    expect(dialog).not_to_be_visible()
    after = p.request.get(BASE+"/api/me",headers=auth).json()
    assert after["coins"] == before["coins"] and "pin-london-trip" in after["outfits"]
    p.get_by_label("Назад", exact=True).click()
    expect(p.locator(".trip-intro .earned")).to_have_count(3)
    hit("Мои результаты")
    expect(p.locator(".journal-collection .earned")).to_have_count(3)
    expect(p.get_by_text("Карточка недели ↗")).to_have_count(0)
    expect(p.locator(".journal-home strong")).to_have_text("1 из 7")
    expect(p.locator(".journal-score b").first).to_have_text("3")
    screen("Journal")
    p.goto(BASE+"/")
    expect(p.locator(".map-passport")).to_contain_text("3/3")
    expect(p.locator(".today-progress")).to_contain_text("Остановки · 3")
    p.locator(".today-progress").scroll_into_view_if_needed()
    screen("PassportProgress")
    p.goto(BASE+"/call?scene=practice-gate")
    hit("перевод")
    expect(p.get_by_text("Чем могу помочь?")).to_be_visible()
    p.fill("#call-line","Where is gate five?")
    hit("Ответить")
    expect(p.get_by_text("It's on your left.",exact=True)).to_be_visible()
    hit("Завершить разговор")
    expect(p.locator(".call-summary")).to_be_visible()
    hit("+ В словарь")
    expect(p.get_by_text("В словаре ✓")).to_be_visible()
    screen("Recap")
    p.goto(BASE+"/words")
    hit("Показать перевод")
    screen("Memory")
    p.get_by_role("button",name="Снова в конце").click()
    hit("Показать перевод")
    p.get_by_role("button",name="Легко",exact=False).last.click()
    expect(p.get_by_text("На сегодня всё!")).to_be_visible()
    p.goto(BASE+"/journal")
    hit("Отель")
    hit("Показать фразу")
    expect(prompt.locator("strong")).to_have_text(first)
    p.route("**/api/words", lambda r:r.abort(), times=1)
    hit("+ В словарь")
    expect(prompt.get_by_role("alert")).to_be_visible()
    hit("+ В словарь")
    expect(prompt.get_by_text("В словаре ✓")).to_be_disabled()
    expect(p.locator(".journal-score b").last).to_have_text("1")
    due = p.request.get(BASE+"/api/words",headers=auth).json()["words"]
    assert len(due) == 1 and due[0]["front"] == first and due[0]["language"] == "en"
    p.evaluate('localStorage.setItem("yappo_style","minimal")')
    p.set_viewport_size({"width":320,"height":560})
    p.goto(BASE+"/trip")
    hit("Аэропорт")
    hit("Показать фразу")
    screen("QuietPassport")
    hit("Пройти снова")
    expect(p.locator(".trip-sound")).to_be_visible()
    assert p.request.get(BASE+"/api/me",headers=auth).json()["passport"] == {"stamps":3, "position":0}
    expect(p.locator(".trip-friend [data-piece=pin-london-trip]")).to_be_visible()
    screen("QuietTrip")
    assert not errors,errors
    print("PASS trip, writing retry, resume, skill levels, collection, call summary and FSRS",flush=True)
    p.close()
    # Synthetic second account checks the non-personal PNG export and full-motion path.
    p = browser.new_page(viewport={"width":390,"height":844}, reduced_motion="no-preference")
    p.on("pageerror",lambda exc:errors.append(str(exc)))
    p.route("https://*/**",lambda r:r.abort())
    token = demo_token(BASE)
    headers = {"Authorization":"Bearer "+token}
    assert p.request.post(BASE+"/api/onboarding",data={**data,"age_band":"adult"},headers=headers).ok
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}")')
    p.goto(BASE+"/trip")
    p.wait_for_function("document.querySelector('.trip-cover video')?.currentTime>0",timeout=12000)
    p.goto(BASE+"/call?scene=practice-gate")
    response=p.request.post(BASE+"/api/call",data={"scene":"practice-gate","text":"Where is gate five?","history":[]},headers=headers)
    assert response.ok
    p.goto(BASE+"/journal")
    with p.expect_download(timeout=12000) as event:
        hit("Карточка недели ↗")
    assert event.value.suggested_filename == "yappo-week.png"
    assert event.value.path().read_bytes()[:8] == bytes.fromhex("89504e470d0a1a0a")
    assert not errors,errors
    p.close()
    print("PASS video playback and anonymous weekly PNG", flush=True)


if __name__=="__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"),
                                     args=["--autoplay-policy=no-user-gesture-required"])
        run(browser)
        browser.close()
