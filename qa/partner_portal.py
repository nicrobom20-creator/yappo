"""Loopback-only UI checks. Partner data, links and financial actions stay in the browser."""
import os
from shutil import which

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + str(int(os.getenv("YAPPO_PORTAL_TEST_PORT", "3033")))
OFFER = dict(share="0.50", hold_days=14, min_payout="1000", bot_username="ExampleBot",
             month_share="89.55", year_share="899.55")
WIDTHS = (320, 360, 393, 430, 768, 1024, 1440)


def test_portal(browser, telegram):
    context = browser.new_context(reduced_motion="reduce", viewport={"width": 393, "height": 852})
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    context.add_cookies([dict(name="yappo_partner_csrf", value="local", url=BASE)])
    page = context.new_page()
    page.set_default_timeout(10000)
    if telegram:
        page.add_init_script("localStorage.setItem('yappo_partner_token','fixture')")
    errors, requests, analytics = [], [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("https://*/**", lambda r: r.abort())
    profile = dict(
        channel="Длинное название " * 7, audience=72500, offer=OFFER, status="active",
        balances=dict(available="12999.99", paid="110000.20", held="230.18", debt="0"),
        payout_method="sbp", payout_mask="+7…0000", earned_period="1234.56",
        links=[dict(id=1, title="Публикация", code="example", clicks=12, signups=2, purchases=1,
                    earned="123.40", url="https://t.me/ExampleBot?start=p_example")],
        series=[dict(day="2026-04-02", amount="100.00"), dict(day="2026-04-03", amount="500")],
        funnel=dict(clicks=15, signups=2, purchases=1, click_to_purchase=6.7),
    )

    def endpoint(route):
        req = route.request
        path = req.url.split("/api/partners/")[-1]
        requests.append((req.method, path))
        if path == "offer":
            return route.fulfill(json=OFFER)
        if telegram:
            assert req.headers.get("authorization") == "Bearer fixture"
            assert "cookie" not in req.headers
        elif req.method != "GET":
            assert req.headers.get("x-csrf-token") == "local"
        if path == "me":
            return route.fulfill(json=profile)
        if path == "links":
            profile["links"].append(dict(profile["links"][0], id=2, title=req.post_data_json["title"]))
            return route.fulfill(json=profile)
        if path.startswith("analytics?"):
            analytics.append(path)
            return route.fulfill(json=dict(series=[dict(day="2026-04-02", revenue="20", clicks=3, starts=0)],
                                            earned="20.00", epc="1.00", comparison=[],
                                            funnel=dict(clicks=3, starts=0, payments=0, click_to_pay=0)))
        if path == "payouts":
            if req.method == "POST":
                return route.fulfill(status=400, json=dict(detail="Заявка на проверке"))
            return route.fulfill(json=dict(items=[], profile=profile))
        if path == "promo-codes":
            return route.fulfill(json=dict(items=[], limit=5, active=0, tier="micro"))
        errors.append("Unexpected request " + path)
        route.fulfill(status=400, json={})

    def layout():
        for width in WIDTHS:
            page.set_viewport_size(dict(width=width, height=852))
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (page.url, width)
            assert page.evaluate("""() => [...document.querySelectorAll('.p-tabs a, .p-btn, .p-ghost, .p-login')]
              .every(el=>{const r=el.getBoundingClientRect();return r.left>=-1 && r.right<=innerWidth+1
              && el.scrollWidth <= el.clientWidth+1})"""), (page.url, width, "button")
        page.set_viewport_size(dict(width=393, height=852))

    page.route("**/api/**", endpoint)
    page.goto(BASE + "/partners")
    expect(page.locator(".p-script h1")).to_be_visible()
    layout()
    page.locator("a[href='#calc']").click()
    expect(page.locator("#calc")).to_be_in_viewport()
    assert page.evaluate("""() => document.querySelector('.p-stage').getBoundingClientRect().bottom < 3""")
    before = page.locator("output").inner_text()
    page.locator("#calc input").first.press("ArrowRight")
    expect(page.locator("output")).not_to_have_text(before)
    assert not page.locator(".p-live").count()
    page.goto(BASE + "/partners/dashboard")
    expect(page.locator(".p-balance")).to_be_visible()
    layout()
    expect(page.locator(".p-tabs a")).to_have_count(4 if telegram else 5)
    page.get_by_role("button", name="Скопировать ссылку").click()
    expect(page.get_by_text("Скопировано", exact=True)).to_be_visible()
    assert page.evaluate("navigator.clipboard.readText()") == profile["links"][0]["url"]
    with page.expect_download() as qr:
        page.get_by_role("button", name="Скачать QR").click()
    assert qr.value.suggested_filename == "yappo-example.gif"
    if not telegram:
        page.get_by_role("button", name="7 дн.").click()
        expect(page.locator(".p-chart")).to_be_visible()
        assert "analytics?days=7" in analytics
        page.locator(".p-tabs a[href$=promo]").click()
        expect(page.get_by_text("Создать код")).to_be_enabled()
        layout()
    page.locator(".p-tabs a[href$=links]").click()
    page.get_by_placeholder("Название ссылки").fill("Пост апреля")
    page.get_by_role("button", name="Создать ссылку").click()
    expect(page.get_by_text("Пост апреля", exact=True)).to_be_visible()
    layout()
    page.locator(".p-tabs a[href$=materials]").click()
    expect(page.locator(".p-banners a")).to_have_count(3)
    expect(page.locator(".p-short video")).to_be_visible()
    with page.expect_download() as clip:
        page.get_by_role("link", name="Скачать видео").click()
    assert clip.value.suggested_filename == "Yappo-London.mp4" and clip.value.path().stat().st_size>10000
    page.get_by_role("button", name="Скопировать подпись").click()
    assert profile["links"][0]["url"] in page.evaluate("navigator.clipboard.readText()")
    layout()
    page.locator(".p-tabs a[href$=payouts]").click()
    layout()
    page.get_by_role("button", name="Запросить выплату").click()
    assert ("POST", "payouts") not in requests
    page.get_by_role("button", name="Отмена").click()
    page.get_by_role("button", name="Запросить выплату").click()
    page.get_by_role("button", name="Подтвердить").click()
    expect(page.locator("[role=alert]")).to_contain_text("Заявка на проверке")
    assert requests.count(("POST", "payouts")) == 1
    assert requests.count(("POST", "links")) == 1
    assert requests.count(("GET", "me")) == 1
    if telegram:
        assert not analytics
    assert not errors, errors
    context.close()
    print("PASS", "Telegram" if telegram else "cookie", WIDTHS, flush=True)


def test_bot_entry(browser):
    context = browser.new_context(reduced_motion="reduce", viewport={"width": 390, "height": 844},
                                  has_touch=True, is_mobile=True)
    context.add_cookies([dict(name="yappo_partner_csrf", value="other", url=BASE)])
    page = context.new_page()
    page.set_default_timeout(10000)
    page.add_init_script("""
      localStorage.setItem('yappo_partner_token','another-browser-account');
      if (location.pathname === '/partners/telegram')
        window.Telegram = { WebApp:{ initData:'signed-fixture', ready(){} } };
    """)
    page.route("https://*/**", lambda r: r.abort())
    events = []
    def endpoint(route):
        req = route.request
        path = req.url.split("/api/partners/")[-1]
        events.append(path)
        if path == "offer":
            return route.fulfill(json=dict(OFFER, partners_bot_username="ExamplePartnersBot"))
        assert "cookie" not in req.headers and "x-csrf-token" not in req.headers
        if path == "auth/telegram":
            assert req.post_data_json == dict(init_data="signed-fixture")
            return route.fulfill(json=dict(token="in-memory"))
        assert path == "me" and req.headers.get("authorization") == "Bearer in-memory"
        return route.fulfill(json=dict(status="pending", channel="Проверка"))

    page.route("**/api/**", endpoint)
    # Telegram supplies launch data in the fragment even if the SDK cannot load.
    page.goto(BASE + "/partners#tgWebAppData=signed-fixture&tgWebAppPlatform=ios")
    entry = page.locator(".p-intro a.p-btn")
    expect(entry).to_have_attribute("href", "/partners/telegram")
    expect(entry).to_contain_text("Стать партнёром")
    page.evaluate("document.fonts.ready")
    entry.tap()
    expect(page.get_by_text("Заявка на проверке")).to_be_visible()
    assert events.count("auth/telegram") == events.count("me") == 1
    page.get_by_role("button", name="Выйти").tap()
    expect(entry).to_be_visible()
    expect(entry).to_have_attribute("href", "/partners/telegram")
    assert page.evaluate("localStorage.getItem('yappo_partner_token')") == "another-browser-account"
    page.goto(BASE + "/partners/telegram")
    expect(page.get_by_text("Заявка на проверке")).to_be_visible()
    assert events.count("auth/telegram") == events.count("me") == 2
    context.close()
    print("PASS Telegram menu and direct cabinet entry", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for telegram in (True, False):
            test_portal(browser, telegram)
        test_bot_entry(browser)
        browser.close()
