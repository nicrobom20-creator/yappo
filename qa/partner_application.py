"""Loopback-only applications. Synthetic accounts and confirmation codes stay in the browser."""
from shutil import which
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from partner_portal import BASE, OFFER


def exercise(browser, *, telegram, smtp, repeat=False, delivery_failed=False):
    context = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce",
                                  has_touch=True, is_mobile=True)
    context.add_cookies([dict(name="yappo_partner_csrf", value="cookie-account", url=BASE),
                         dict(name="yappo_form", value="signup-form", url=BASE)])
    page = context.new_page()
    page.set_default_timeout(10000)
    if telegram:
        page.add_init_script("window.Telegram={WebApp:{initData:'fixture',ready(){}}}")
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(BASE + "/") else route.abort())
    email = "test@example.com"
    password = uuid4().hex
    source = dict(channel="Школа", audience=470, channel_url="@example", promotion="Пост об уроке")
    state = dict(status="", has_credentials=False, smtp=smtp)
    if repeat:
        state.update(source, status="rejected", has_credentials=True, email=email, email_verified=True)
    events, errors = [], []
    page.on("pageerror", lambda exc: errors.append(type(exc).__name__))

    def endpoint(route):
        req = route.request
        path = req.url.split("/api/partners/")[-1]
        events.append(path)
        if path == "offer":
            return route.fulfill(json=dict(OFFER, smtp=smtp))
        if path == "auth/telegram":
            assert "cookie" not in req.headers
            return route.fulfill(json=dict(token="telegram-session"))
        if telegram:
            assert req.headers.get("authorization") == "Bearer telegram-session"
            assert "cookie" not in req.headers and "x-csrf-token" not in req.headers
        elif req.method != "GET":
            csrf = "signup-form" if path == "register" else "cookie-account"
            assert req.headers.get("x-csrf-token") == csrf
        if path == "me":
            if state.pop("simulate_error", False):
                return route.fulfill(status=503, json={"detail": "Не удалось получить статус"})
            return route.fulfill(json=state)
        if path == ("apply" if telegram else "register"):
            payload = req.post_data_json
            if not repeat:
                assert payload.pop("email") == email and payload.pop("password") == password
            assert payload == source
            verification = dict(email_verification_required=not repeat, resend_after=2 if delivery_failed else 0)
            state.update(source, status="pending", email=email, has_credentials=True, **verification)
            response = dict(need="email" if smtp and not delivery_failed else "owner", **verification)
            if telegram:
                response.update(state)
            return route.fulfill(json=response)
        if path == "resend":
            return route.fulfill(json=dict(ok=True, need="email", resend_after=60))
        if path == "verify-email":
            if req.post_data_json == dict(code="123456"):
                return route.fulfill(status=400, json=dict(detail="Неверный код"))
            assert req.post_data_json == dict(code="654321")
            state.update(email_verified=True, email_verification_required=False, resend_after=0)
            return route.fulfill(json=dict(ok=True))
        errors.append("Unexpected endpoint " + path)
        route.fulfill(status=404, json={})

    page.route("**/api/**", endpoint)
    page.goto(BASE + ("/partners/telegram" if telegram else "/partners/register"))
    form = page.locator("form.p-application")
    expect(form).to_be_visible()
    for width in (320, 390, 768, 1280):
        page.set_viewport_size(dict(width=width, height=844))
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    page.set_viewport_size(dict(width=390, height=844))
    submit = form.locator("button[type=submit]")
    expect(form.locator('[name=phone]')).to_have_count(0)
    if repeat:
        expect(form.locator('[name=email],[name=password]')).to_have_count(0)
        expect(form.locator('[name=channel]')).to_have_value(source["channel"])
    else:
        submit.click()
        assert "register" not in events and "apply" not in events
        form.get_by_label("Электронная почта").fill(email)
        secret = form.get_by_label("Придумайте пароль")
        secret.fill(password)
        form.get_by_role("button", name="Показать пароль").click()
        expect(secret).to_have_attribute("type", "text")
        form.get_by_role("button", name="Скрыть пароль").click()
        expect(secret).to_have_attribute("type", "password")
        for key in ("channel", "audience", "promotion"):
            form.locator(f"[name={key}]").fill(str(source[key]))
        address = form.locator("[name=channel_url]")
        address.fill("https://t.me/channel/123")
        submit.click()
        assert "register" not in events and "apply" not in events
        address.fill(source["channel_url"])
    submit.click()
    wrong = telegram and smtp and not repeat and not delivery_failed
    if not repeat:
        otp = page.get_by_label("Код из письма")
        expect(otp).to_have_attribute("autocomplete", "one-time-code")
        expect(page.get_by_text("Заявка на проверке")).to_have_count(0)
        if delivery_failed or not smtp:
            expect(page.get_by_text("Письмо пока не отправлено.", exact=False)).to_be_visible()
        if delivery_failed:
            expect(page.get_by_role("button", name="Повторить через")).to_be_disabled()
        page.set_viewport_size(dict(width=320, height=670))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("button", name="Прислать ещё раз").click()
        expect(page.get_by_text("Новый код отправлен.", exact=False)).to_be_visible()
        expect(page.get_by_role("button", name="Повторить через")).to_be_disabled()
        if wrong:
            otp.fill("123456")
            expect(page.get_by_role("alert")).to_contain_text("Неверный код")
            expect(otp).to_have_value("")
            otp.evaluate("""el => {
                const data = new DataTransfer();
                data.setData("text/plain", "654 321");
                el.dispatchEvent(new ClipboardEvent("paste", {bubbles:true, cancelable:true, clipboardData:data}));
            }""")
        elif telegram:
            otp.fill("65432")
            assert events.count("verify-email") == 0
            otp.press("End")
            otp.press("1")
        else:
            otp.fill("654321")
    expect(page.get_by_role("heading", name="Заявка на проверке")).to_be_visible()
    assert events.count("apply" if telegram else "register") == 1
    assert events.count("verify-email") == int(not repeat) + int(wrong)
    assert events.count("resend") == int(not repeat)
    assert page.evaluate("""raw => ![JSON.stringify(localStorage),JSON.stringify(sessionStorage),
        location.href, document.cookie].some(s => s.includes(raw))""", password)
    if telegram and not smtp:
        checks = events.count("me")
        button = page.get_by_role("button", name="Проверить статус")
        button.click()
        expect(page.get_by_text("Заявка всё ещё на проверке.")).to_be_visible()
        state.update(simulate_error=True)
        button.click()
        expect(page.get_by_role("alert")).to_contain_text("Не удалось получить статус")
        state.update(status="active", balances=dict(available="0", held="0", paid="0", debt="0"), links=[])
        button.click()
        expect(page.locator(".p-balance")).to_be_visible()
        expect(button).to_have_count(0)
        assert events.count("me") == checks + 3
        assert events.count("auth/telegram") == events.count("apply") == 1
    assert not errors, errors
    context.close()
    print("PASS partner signup", "Telegram" if telegram else "browser", "SMTP", smtp, "repeat", repeat, flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        exercise(browser, telegram=True, smtp=True)
        exercise(browser, telegram=True, smtp=False)
        exercise(browser, telegram=True, smtp=True, repeat=True)
        exercise(browser, telegram=True, smtp=True, delivery_failed=True)
        exercise(browser, telegram=False, smtp=True)
        exercise(browser, telegram=False, smtp=True, delivery_failed=True)
        browser.close()
