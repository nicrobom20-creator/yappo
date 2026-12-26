"""Map, profile, quests, settings and preview. Localhost only."""
from pathlib import Path
from shutil import which
import os

from playwright.sync_api import sync_playwright, expect
from voice import BASE, onboard


def run(browser, style):
    p = browser.new_page(viewport={"width":390,"height":844}, is_mobile=True,has_touch=True)
    p.set_default_timeout(7000)
    errors, views, posts = [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: views.append(r.url) if "/views-" in r.url else None)
    p.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    p.route("https://*/**", lambda r:r.abort())
    p.route("**/api/tts*",lambda r:r.abort())
    onboard(p)
    p.add_init_script(f'localStorage.setItem("yappo_style","{style}")')
    p.goto(BASE)
    p.locator(".nw-city").wait_for()
    assert not views
    world = style=="world"
    opener = p.locator(".upcoming-0" if world else ".topic-preview").first
    with p.expect_response("**/api/lessons/en-1-vocab/formats") as response:
        opener.click()
    count = len(response.value.json()["formats"])
    expect(p.locator(".preview-formats b")).to_contain_text(str(count))
    expect(p.get_by_role("dialog")).to_contain_text("Первые слова")
    if world:
        slider = p.get_by_role("slider",name="Повернуть модель")
        slider.wait_for()
        assert len(views)==1 and "views-book" in views[0]
        slider.press("Home")
        expect(slider).to_have_attribute("aria-valuenow","-24")
        bounds = slider.bounding_box()
        x,y=bounds["x"]+112,bounds["y"]+40
        p.mouse.move(x,y)
        p.mouse.down()
        p.mouse.move(x-72,y,steps=6)
        p.mouse.up()
        expect(slider).to_have_attribute("aria-valuenow","12")
    else:
        expect(p.locator(".preview-object")).to_have_count(0)
        assert not views
    for w,h in [(390,844),(320,530)]:
        p.set_viewport_size(dict(width=w,height=h))
        p.wait_for_timeout(225)
        if folder:=os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder)/f"{style}-peek-{w}.png"))
        assert p.locator(".route-preview").evaluate("el=>el.scrollWidth<=el.clientWidth && el.offsetWidth<=innerWidth")
        assert p.locator(".route-preview .nw-go").evaluate("el=>el.getBoundingClientRect().bottom<=innerHeight")
    assert not any("/complete" in url or "/study/" in url for url in posts)
    p.get_by_label("Закрыть обзор").click()
    expect(p.locator(".route-preview")).to_have_count(0)
    p.emulate_media(reduced_motion="reduce")
    opener.click()
    expect(p.locator(".preview-formats")).to_be_visible()
    expect(p.locator(".view-sheet")).to_have_count(0)
    p.keyboard.press("Escape")
    expect(p.locator(".route-preview")).to_have_count(0)
    p.set_viewport_size(dict(width=390,height=844))
    p.get_by_role("link",name="Задания").click()
    p.locator(".chapter-task").nth(1).click()
    expect(p.locator(".nw-city")).to_contain_text("Нью-Йорк")
    p.get_by_role("link",name="Профиль").click()
    p.locator(".passport button").nth(2).click()
    expect(p.locator(".nw-city")).to_contain_text("Сидней")
    p.get_by_label("Язык обучения").click()
    p.locator("#language").wait_for()
    expect(p.locator("#language")).to_be_in_viewport()
    p.get_by_label("Назад", exact=True).click()
    expect(p.locator(".nw-city")).to_be_visible()
    p.get_by_role("link", name="Профиль").click()
    p.get_by_label("Настройки",exact=True).click()
    p.get_by_role("checkbox", name="Разрешаю обработку голоса для распознавания речи").uncheck()
    with p.expect_request("**/api/settings") as settings:
        p.locator(".prefs-save").click()
    assert settings.value.post_data_json=={"consent_voice":False}, settings.value.post_data_json
    p.locator(".journey-profile").wait_for()
    p.get_by_role("link",name="Разговор").click()
    p.get_by_role("button",name="Микрофон").click()
    p.get_by_role("dialog",name="Диктовка").wait_for()
    assert not errors, errors
    p.close()
    print("PASS", style, "lesson formats, motion, route, chapters and settings",flush=True)


if __name__=="__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for style in ["world","minimal"]:
            run(browser,style)
        browser.close()
