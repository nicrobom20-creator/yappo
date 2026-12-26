"""Loopback only. Real stages and render sheets, controlled voice and feed responses."""
import os
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright, expect
from demo_session import demo_token
from voice import BASE, tone


def check(browser, style):
    p=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    p.set_default_timeout(10000)
    p.route("https://*/**",lambda r:r.abort())
    p.route("**/api/tts*",lambda r:r.fulfill(content_type="audio/wav",body=tone(1)))
    sent, loaded, errors = [], [], []
    p.on("pageerror",lambda e: errors.append(str(e)))
    p.on("response", lambda r: loaded.append((r.url.split("/")[-1],r.status)) if "journey/pet-" in r.url else None)
    token = demo_token(BASE)
    auth = {"Authorization":"Bearer "+token}
    data = dict(language="zh" if style=="minimal" else "en", mascot="parrot", daily_goal=10,
                timezone="UTC", consent_voice=False, age_band="teen", consent_terms=True)
    assert p.request.post(BASE+"/api/onboarding", data=data, headers=auth).ok
    home = p.request.get(BASE+"/api/pet",headers=auth).json()
    home["pet"].update(crackers=2)
    p.add_init_script(f'localStorage.setItem("yappo_token","{token}");localStorage.setItem("yappo_style","{style}")')
    p.route("**/api/pet",lambda r:r.fulfill(json=home))
    def handle_feed(route):
        sent.append(route)
        if len(sent) == 2:
            home["pet"]["crackers"]=0
            route.fulfill(json=home)

    p.route("**/api/pet/feed", handle_feed)
    p.goto(BASE+"/pet")
    stage = p.locator(".pet-stage")
    expect(stage).to_be_visible()
    expect(p.locator(".pet-still")).to_have_attribute("src","/journey/pet-egg.webp")
    p.wait_for_function("() => [...document.querySelectorAll('.pet-growth img,.pet-still')].every(e=>e.naturalWidth>0)")
    expect(p.locator(".pet-line b")).to_have_text("你好！" if style=="minimal" else "Hello!")
    assert not [s for s,_ in loaded if "joy" in s]

    def shot(name):
        p.evaluate("document.fonts.ready")
        assert p.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
        [...document.querySelectorAll(".pet-home button,.pet-info")].every(e=>e.scrollWidth<=e.clientWidth+1)""")
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder)/(style+"-"+name+".png")))
    shot("egg")
    for pos,name in enumerate(("egg","chick","teen","captain")):
        p.locator(".pet-growth button").nth(pos).tap()
        expect(p.locator(".pet-still")).to_have_attribute("src",f"/journey/pet-{name}.webp")
        stage.tap()
        if style=="world":
            p.locator(".pet-joy:not([hidden])").wait_for()
            p.wait_for_timeout(440)
            shot(name+"-motion")
            p.locator(".pet-joy[hidden]").wait_for(state="attached")
        else:
            expect(p.locator(".pet-joy")).to_have_count(0)
        if pos:
            expect(p.locator(".pet-actions")).to_contain_text("К моему Яппо")
    assert not sent
    assert all(status in (200,304) for _,status in loaded), loaded
    if style=="world":
        assert ("pet-room.webp",200) in loaded and len({s for s,_ in loaded if "joy" in s})==4
    else:
        assert not [s for s,_ in loaded if "joy" in s or "room" in s]
    p.get_by_text("К моему Яппо",exact=True).tap()
    p.emulate_media(reduced_motion="reduce")
    p.set_viewport_size({"width":320,"height":530})
    stage.tap()
    expect(p.locator(".pet-joy,.city-air")).to_have_count(0)
    shot("small")
    feed = p.get_by_text("Покормить",exact=False)
    with p.expect_request("**/api/pet/feed"):
        feed.dblclick(force=True)
    expect(feed).to_have_count(0)
    assert len(sent)==1
    assert sent[0].request.post_data_json=={"expected_crackers":2}
    sent[0].abort()
    expect(p.get_by_role("alert")).to_be_visible()
    assert len(sent)==1
    home["pet"]["crackers"]=1
    p.get_by_text("Обновить",exact=True).click()
    expect(feed).to_have_text("Покормить · ×1")
    # Playwright can report request before the route handler has run.
    # Wait for the actual response before inspecting the second call.
    with p.expect_response("**/api/pet/feed"):
        feed.click()
    assert len(sent)==2
    assert sent[1].request.post_data_json=={"expected_crackers":1}
    expect(p.get_by_text("К урокам",exact=True)).to_be_visible()
    expect(p.locator(".pet-info")).to_contain_text("Яппо съел крекер!")
    assert not errors, errors
    p.close()
    print("PASS",style,"4 stages, speech button, motion preference, limited loading, lost confirmation, single feed")


if __name__=="__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for style in ["world","minimal"]:
            check(browser,style)
        browser.close()
