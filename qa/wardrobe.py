"""Loopback demo. Read the actual catalogue, simulate equipped items and block shop writes."""
import os
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright

from demo_session import demo_token

BASE = "http://127.0.0.1:" + str(int(os.getenv("YAPPO_QA_PORT", "3033")))


def run(browser, style):
    p = browser.new_page(viewport={"width": 320, "height": 530},
                         is_mobile=True, has_touch=True, reduced_motion="no-preference")
    p.set_default_timeout(10000)
    errors, writes = [], []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.route("https://*/**", lambda r: r.abort())

    def prevent_write(route):
        writes.append(route.request.url)
        route.abort()

    p.route("**/api/shop/**", prevent_write)
    token = demo_token(BASE)
    auth = {"Authorization": "Bearer " + token}
    data = dict(language="en", mascot="parrot", daily_goal=10, timezone="UTC", age_band="teen", consent_terms=True)
    assert p.request.post(BASE + "/api/onboarding", data=data, headers=auth).ok
    catalog = p.request.get(BASE + "/api/shop", headers=auth).json()
    catalog.update(coins=1_000_000, equipped=dict(head="beret", face="glasses", neck="ribbon",
                                                body="trench", accessory="goldmic"))
    for item in catalog["items"]:
        item["owned"] = item["equipped"] = item["id"] in catalog["equipped"].values()
    p.route("**/api/shop", lambda r: r.fulfill(json=catalog) if r.request.method == "GET" else prevent_write(r))
    p.add_init_script(f'localStorage.setItem("yappo_token", "{token}");localStorage.setItem("yappo_style","{style}")')
    p.goto(BASE + "/shop")
    p.locator(".wr-name").first.wait_for()
    dialog = p.get_by_role("dialog", name="Примерка")

    def check(view):
        p.evaluate("document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert p.evaluate("""() => [...document.querySelectorAll('.wr-head,.wr-slot,.wr-name,dialog[open]')]
            .every(el => el.scrollWidth <= el.clientWidth + 1 && el.scrollHeight <= el.clientHeight + 1)"""), view
        if folder := os.getenv("YAPPO_SHOTS"):
            p.screenshot(path=str(Path(folder) / (style + "-" + view + ".png")))

    def try_on(name):
        p.get_by_label("Примерить · " + name, exact=True).click()
        expect(dialog).to_be_visible()

    def close():
        dialog.get_by_label("Закрыть примерку").click()
        expect(dialog).not_to_be_visible()

    check("full")
    expect(p.locator(".wr-tabs").get_by_text("Наборы", exact=True)).to_be_in_viewport(ratio=0.98)
    assert "1 000 000" in p.locator(".wr-balance").inner_text().replace("\xa0", " ")
    assert "★" not in p.locator(".wr-screen").inner_text()
    assert p.locator(".wr-head button,.wr-slot-off,.wr-tab").evaluate_all(
        "buttons => buttons.every(b=> b.clientWidth >= 42 && b.clientHeight >= 42)")
    try_on("Шарф")
    expect(dialog.locator("#wr-change [aria-hidden=false]")).to_contain_text("Лента → Шарф")
    expect(dialog.get_by_text("Купить за 50 монет", exact=True)).to_be_enabled()
    expect(dialog.locator(".studio-motion" if style == "world" else ".studio-still")).to_be_visible()
    expect(dialog.locator("[data-piece=scarf]")).to_have_count(1)
    expect(dialog.locator("[data-piece=ribbon]")).to_have_count(0)
    check("fitting")
    frame = dialog.locator(".wr-fit-stage").bounding_box()
    dialog.get_by_text("Сейчас", exact=True).click()
    expect(dialog.locator("#wr-change [aria-hidden=false]")).to_contain_text("Надето · Лента")
    assert dialog.locator(".wr-fit-stage").bounding_box() == frame
    expect(dialog.locator("[data-piece=ribbon]")).to_have_count(1)
    expect(dialog.locator("[data-piece=scarf]")).to_have_count(0)
    expect(dialog.locator("[data-piece=glasses]")).to_have_count(1)
    expect(dialog.get_by_text("Купить за 50 монет", exact=True)).to_have_count(0)
    check("now")
    dialog.get_by_text("Примерка", exact=True).click()
    expect(dialog.locator("[data-piece=scarf]")).to_have_count(1)
    p.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()
    expect(p.locator(".wr-mirror [data-piece=ribbon]")).to_have_count(1)
    p.locator(".wr-slot").filter(has_text="Шея").click()
    expect(p.locator(".wr-tab.is-on")).to_have_text("Шея")
    expect(p.locator(".wr-tab.is-on")).to_be_in_viewport(ratio=0.95)
    p.locator(".wr-tabs").get_by_text("Наборы", exact=True).click()
    p.locator(".wr-set-piece").first.click()
    expect(dialog).to_be_visible()
    close()

    wings = next(item for item in catalog["items"] if item["id"] == "pin-london-trip")
    city = next(item for item in catalog["items"] if item.get("souvenir") and item != wings)
    trip_link = BASE + "/shop?pin=london-trip"
    p.goto(trip_link)
    expect(dialog.locator("#wr-item")).to_have_text("Крылья Лондона")
    expect(dialog.locator("[data-piece=pin-london-trip]")).to_have_count(1)
    expect(dialog.locator("[data-piece=goldmic],.wr-price-line")).to_have_count(0)
    expect(dialog.locator("#wr-change [aria-hidden=false]")).to_contain_text("3 остановки")
    expect(dialog.get_by_text("К поездке по Лондону", exact=True)).to_be_visible()
    check("wings")
    dialog.get_by_text("Сейчас", exact=True).click()
    expect(dialog.locator("[data-piece=goldmic]")).to_have_count(1)
    expect(dialog.locator("[data-piece=pin-london-trip]")).to_have_count(0)
    close()
    expect(p.locator(".wr-grid .wr-name").first).to_have_text(wings["name"])
    expect(p.locator(".wr-mirror [data-piece=goldmic]")).to_have_count(1)
    p.locator(".wr-tabs").get_by_text("Мои", exact=True).click()
    p.locator(".wr-tabs").get_by_text("Города", exact=True).click()
    expect(dialog).not_to_be_visible()
    try_on(wings["name"])
    dialog.get_by_text("К поездке по Лондону", exact=True).click()
    p.wait_for_url("**/trip")

    p.goto(BASE + "/shop?pin=" + city["souvenir"])
    expect(p.locator(".wr-grid .wr-name").first).to_have_text(city["name"])
    expect(dialog).not_to_be_visible()
    wings["owned"] = True
    p.goto(trip_link)
    expect(dialog.get_by_text("Надеть", exact=True)).to_be_enabled()
    expect(dialog.locator(".wr-price-line")).to_have_count(0)
    close()
    expect(p.locator(".wr-mirror [data-piece=goldmic]")).to_have_count(1)
    p.get_by_role("button", name="Назад", exact=True).click()
    p.wait_for_url("**/journal")

    wings["owned"] = False
    me = p.request.get(BASE + "/api/me", headers=auth).json()
    p.route("**/api/me", lambda r: r.fulfill(json={**me, "language": "fr"}))
    p.goto(trip_link)
    expect(dialog.get_by_text("Выбрать язык", exact=True)).to_be_visible()
    expect(dialog.get_by_text("К поездке по Лондону", exact=True)).to_have_count(0)
    dialog.get_by_text("Выбрать язык", exact=True).click()
    p.wait_for_url("**/settings#language")
    p.unroute("**/api/me")

    catalog["coins"] = 0
    catalog["equipped"] = {}
    for item in catalog["items"]:
        item["owned"] = item["equipped"] = False
    p.goto(BASE + "/shop")
    try_on("Очки")
    expect(dialog.get_by_text("Нужно ещё 40 монет", exact=True)).to_be_disabled()
    check("low")
    close()
    try_on("Корона")
    expect(dialog.get_by_text("Узнать о Premium", exact=True)).to_be_visible()
    close()
    try_on("Золотой микрофон")
    expect(dialog.get_by_text("Узнать о Premium", exact=True)).to_have_count(0)
    check("promo")
    dialog.get_by_text("Ввести промокод в профиле").click()
    p.wait_for_url("**/profile#promo")
    promo = p.get_by_role("dialog",name="Промокод")
    expect(promo).to_be_visible()
    field = promo.get_by_label("Код партнёра")
    field.fill("test")
    expect(field).to_have_value("TEST")
    attempts = []
    p.route("**/api/promo/redeem", lambda r: attempts.append(r))
    field.press("Enter")
    expect(promo.get_by_text("Проверяем…")).to_be_disabled()
    assert len(attempts)==1
    attempts[0].fulfill(json={"message":"Промокод активирован"})
    expect(promo.get_by_role("status")).to_contain_text("Промокод активирован")
    expect(promo.get_by_text("Активировать",exact=True)).to_have_count(0)
    promo.get_by_text("Закрыть",exact=True).click()
    p.wait_for_url("**/profile")
    expect(promo).not_to_be_visible()
    assert not errors and not writes, (errors, writes)
    print("PASS", style, "coin labels, compare, slots, sets, city and trip pins, Premium, promo and no shop writes", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for mode in ("minimal", "world"):
            run(browser, mode)
        browser.close()
