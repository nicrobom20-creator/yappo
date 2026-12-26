"""Loopback only. No real payment provider, Stars invoice or Telegram token."""
import os
import uuid
from shutil import which

from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:3033"


def check(browser):
    p = browser.new_page(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
    p.set_default_timeout(12000)
    errors, requests = [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("https://*/**", lambda r: r.abort())
    email = uuid.uuid4().hex + "@example.com"
    password = uuid.uuid4().hex
    auth = p.request.post(BASE + "/api/auth/register", data={"email": email, "password": password}).json()
    headers = {"Authorization": "Bearer " + auth["token"]}
    assert p.request.post(BASE + "/api/onboarding", headers=headers, data=dict(
        language="en", mascot="parrot", daily_goal=10, timezone="UTC", age_band="teen", consent_terms=True)).ok

    def checkout(route):
        requests.append(route.request.post_data_json)
        route.fulfill(json={"pay_url": "https://checkout.example/pay", "order_id": "test"})

    p.route("**/api/billing/checkout", checkout)
    p.route("https://checkout.example/pay", lambda r: r.fulfill(content_type="text/html", body="test"))
    # Load the SDK stub at the same point as the real script, before React mounts.
    p.route("https://telegram.org/js/telegram-web-app.js", lambda route: route.fulfill(
        content_type="application/javascript", body="""
        const launch = new URLSearchParams(location.hash.slice(1));
        window.Telegram = {WebApp: {
          platform: launch.get("tgWebAppPlatform") || "unknown",
          initData: launch.get("tgWebAppData") || "", ready(){}, expand(){},
          openLink(url) { window.externalCheckout = url; },
          openInvoice(url, callback) {
            window.invoiceUrl = url;
            callback("cancelled");
          }
        }};
    """))
    p.goto(BASE + "/premium")
    p.get_by_text("Войти по почте").click()
    p.locator("#yappo-email").fill(email)
    p.locator("#yappo-password").fill(password)
    p.get_by_role("button", name="Войти", exact=True).click()
    for plan, price in (("year", "1 999"), ("month", "199"), ("gift", "199")):
        if plan != "year":
            p.goto(BASE + ("/gift" if plan == "gift" else "/premium"))
        if plan == "month":
            p.locator(".plan-card").first.click()
        button = p.get_by_role("button", name="Оплатить по СБП")
        expect(button).to_be_visible()
        assert "".join(button.inner_text().split()).endswith(price.replace(" ", "") + "₽")
        expect(p.get_by_text("В кассе RollyPay", exact=False)).to_be_visible()
        if plan == "year" and os.getenv("CHECKOUT_SCREENSHOT"):
            p.wait_for_timeout(600)
            p.screenshot(path=os.environ["CHECKOUT_SCREENSHOT"], full_page=True)
        button.click()
        p.wait_for_url("https://checkout.example/pay")
        assert requests[-1] == {"plan": plan, "return_to": "web"}
    p.goto(BASE + "/premium?paid=1&order_id=unknown")
    expect(p.get_by_text("Счёт не найден", exact=False)).to_be_visible()
    assert "Оплата подтверждена" not in p.locator("body").inner_text()
    p.route("**/api/billing/sync", lambda r: r.fulfill(json={
        "order_id": "gift1", "state": "paid", "plan": "gift"}) if r.request.post_data_json.get("order_id") == "gift1" else r.continue_())
    p.route("**/api/gifts?order_id=gift1", lambda r: r.fulfill(json={"link": "https://example.com/gift1"}))
    p.goto(BASE + "/gift?paid=1&order_id=gift1")
    expect(p.get_by_text("https://example.com/gift1")).to_be_visible()
    invoices = []

    def invoice(route):
        invoices.append(route.request.post_data_json)
        route.fulfill(json={"invoice_link": "https://t.me/$test", "order_id": "test-invoice"})

    p.route("**/api/payments/stars/invoice", invoice)
    auth["user"] = p.request.get(BASE + "/api/me", headers=headers).json()
    p.route("**/api/auth/telegram", lambda r: r.fulfill(json=auth))
    p.goto(BASE + "/premium#tgWebAppPlatform=ios&tgWebAppData=loopback")
    gold = p.locator(".paywall button.nw-gold")
    expect(gold).to_be_visible()
    prices = p.request.get(BASE + "/api/public").json()["stars"]
    assert p.evaluate("window.Telegram?.WebApp?.platform === 'ios' && typeof window.Telegram.WebApp.openInvoice === 'function'")
    expect(gold).to_have_text(f"Оплатить · {prices['year']} Stars")
    month = p.locator(".plan-card").first
    expect(month).to_contain_text(f"{prices['month']} Stars")
    p.evaluate("() => document.fonts.ready")
    month.click()
    expect(month).to_have_class("plan-card is-on")
    expect(gold).to_have_text(f"Оплатить · {prices['month']} Stars")
    expect(gold).to_be_visible()
    with p.expect_response(BASE + "/api/payments/stars/invoice") as issued:
        gold.click()
    assert issued.value.ok
    p.wait_for_function("() => window.invoiceUrl !== undefined")
    assert p.evaluate("window.invoiceUrl") == "https://t.me/$test"
    expect(gold).to_be_enabled()
    assert invoices == [{"plan": "month"}]
    assert "СБП" not in p.locator("body").inner_text()
    assert len(requests) == 3 and not errors, (requests, errors)
    # With a live store configured, Telegram opens the external checkout without leaving the Mini App.
    public = p.request.get(BASE + "/api/public").json()
    assert public["prices"] == {"month": "199.00", "year": "1999.00"}
    assert public["stars"] == {"month": 199, "year": 1999}
    p.route("**/api/public", lambda route: route.fulfill(json={**public, "rollypay_enabled": True}))
    p.goto(BASE + "/premium?checkout=both#tgWebAppPlatform=ios&tgWebAppData=loopback")
    rubles = p.get_by_role("button", name="СБП или карта")
    for plan, amount in (("year", 1999), ("month", 199)):
        if plan == "month":
            p.set_viewport_size({"width": 320, "height": 740})
            month.click()
        expect(rubles).to_be_visible()
        expect(gold).to_have_text(f"Оплатить · {amount} Stars")
        assert "".join(rubles.inner_text().split()).endswith(f"{amount}₽")
        expect(p.get_by_text("В кассе RollyPay", exact=False)).to_be_visible()
        p.evaluate("() => document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        if plan == "year" and os.getenv("TG_CHECKOUT_SCREENSHOT"):
            p.wait_for_timeout(600)
            p.screenshot(path=os.environ["TG_CHECKOUT_SCREENSHOT"], full_page=True)
        p.evaluate("window.externalCheckout = null")
        rubles.click()
        p.wait_for_function("() => window.externalCheckout === 'https://checkout.example/pay'")
        assert requests[-1] == {"plan": plan, "return_to": "bot"}
        assert p.url.startswith(BASE + "/premium")
    assert len(requests) == 5 and not errors, (requests, errors)
    assert invoices == [{"plan": "month"}]
    expect(gold).to_be_enabled()
    gold.click()
    p.wait_for_function("() => window.invoiceUrl === 'https://t.me/$test'")
    assert invoices == [{"plan": "month"}, {"plan": "month"}]
    print("OK: Telegram RollyPay month/year, Stars and return to bot")
    p.set_viewport_size({"width": 375, "height": 812})
    # Even in React StrictMode the one-time partner login link must be consumed just once.
    exchanges = []
    p.route("**/api/partners/offer", lambda r: r.fulfill(json={
        "bot_username": "ExampleLearningBot", "partners_bot_username": "ExamplePartnersBot"}))
    def assert_widths():
        for width in (320, 360, 375, 414):
            p.set_viewport_size({"width": width, "height": 812})
            p.evaluate("() => document.fonts.ready")
            assert p.evaluate("document.documentElement.scrollWidth") <= width, (width, p.url)
            assert p.evaluate("""() => {
                const top = document.querySelector('.p-top');
                const logo = top.firstElementChild, actions = top.lastElementChild;
                return logo.getBoundingClientRect().right <= actions.getBoundingClientRect().left;
            }""")
        p.set_viewport_size({"width": 375, "height": 812})

    p.goto(BASE + "/partners")
    expect(p.locator("a.p-tg")).to_have_attribute("href", "https://t.me/ExamplePartnersBot?start=partner")

    assert_widths()

    def exchange(route):
        exchanges.append(route.request.post_data_json)
        route.fulfill(json={"token": "local-portal-only"})

    p.route("**/api/partners/auth/link", exchange)
    p.route("**/api/partners/me", lambda r: r.fulfill(json={"status": "pending"}))
    p.goto(BASE + "/partners/enter#token=local-only")
    p.wait_for_url(BASE + "/partners/dashboard")
    expect(p.get_by_text("Обзор", exact=True).first).to_be_attached()
    assert_widths()
    assert exchanges == [{"token": "local-only"}] and not errors, (exchanges, errors)
    print("OK: partner bot link and one-time cabinet login")
    print("OK: email sign-in, year/month/gift hosted checkout, unknown order, gift return, Telegram Stars")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        check(browser)
        browser.close()
