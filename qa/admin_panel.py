"""Private admin Mini App journeys. Only the built client is served over loopback."""
import os
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


BASE = "http://127.0.0.1:" + str(int(os.getenv("YAPPO_ADMIN_TEST_PORT", "3033")))
WIDTHS = (320, 393, 430)
STAMP = "2026-04-07T10:21:00"
PERSON = dict(id=45, public_id="YP-AA0045", name="Александра " * 4, username="local_student_with_long_name",
              telegram_id=7700000045, account="telegram", language="fr", onboarded=True, last_study_at=STAMP,
              created_at=STAMP, xp=300, level=4, streak=2, premium=True, premium_until="2026-05-01T10:21:00")
OTHER = dict(PERSON, id=44, public_id="YP-AA0044", name="Антон", language="en", username="",
             telegram_id=7700000044, created_at="2026-04-01T10:21:00")
HANDLE = "@" + PERSON["username"]
ORDER = dict(amount="199", currency="XTR", plan="month", status="paid", test=False, created_at=STAMP)
FACTS = dict(source_label="Видео", lessons_completed=3, lesson_mistakes=1, review_phrases=1, achievements=1,
             words=5, coins=837, daily_goal=15, chats=7, call_turns=4, placement_level="base", cefr="A2",
             reminders_on=False, voice_enabled=True, paid_count=1, paid_stars=199, paid_rub="0.00",
             invalid_payments=0, recent_lessons=[dict(title="Знакомство", completed_at=STAMP, mistakes=1, xp=16)])
STATS = dict(users=2, new_today=1, new_7d=2, dau=1, wau=2, mau=2, telegram=2, with_username=1, onboarded=2,
             premium=2, first_lesson_users=1, first_lesson_percent=50, completed_lessons=3, as_of=STAMP,
             languages={"fr": 1, "en": 1}, retention={"d1": dict(percent=None, cohort=0, returned=0)},
             campaigns=[], pilot=dict(opened=0, first=0, finished=0, daily=0, passed=0),
             revenue_rub=0, stars_received=199, invalid_payments=0)
PAYOUT = dict(id=17, channel="Английский за кофе", amount="1250.00", method="sbp", mask="СБП · •••• 1234",
              status="requested", created_at=STAMP, paid_at="")
DESTINATION = "+70000001234"


def payout_snapshot(row):
    channel = dict(id=5, channel=row["channel"], username="", status="active", audience=18700,
                   signups=34, purchases=14, revenue="2786.00", owed="0.00", held="3.70",
                   submitted_at=STAMP, application_number=1, tier="medium")
    return dict(summary=dict(active=1, pending=0, revenue=channel["revenue"], owed=row["amount"],
                             held=channel["held"], payout_requests=int(row["status"] != "rejected")),
                rules=dict(share="0.5", hold_days=14, min_payout="1000", stars_fee_rate="0.1",
                           rollypay_fee_rate="0.1"), partners=[channel], payouts=[row])


def review_payout(page, actions, layout):
    page.get_by_role("button", name="Партнёры", exact=True).tap()
    card = page.locator("article").filter(has_text=PAYOUT["mask"])
    expect(card).to_contain_text("На рассмотрении")
    show = card.get_by_role("button", name="Показать реквизиты на 30 секунд")
    paid = card.get_by_role("button", name="Отметить как выплаченную")
    expect(show).to_have_count(0)
    expect(paid).to_have_count(0)
    expect(page.locator("body")).not_to_contain_text(DESTINATION)
    card.get_by_role("button", name="Одобрить", exact=True).tap()
    card.get_by_role("button", name="Одобрить заявку").tap()
    expect(card).to_contain_text("Одобрена")
    expect(show).to_have_attribute("aria-expanded", "false")
    expect(page.locator("body")).not_to_contain_text(DESTINATION)
    assert actions == ["approve"]
    layout()
    show.tap()
    expect(page.get_by_text("local-access-denied", exact=True)).to_be_visible()
    expect(page.locator("body")).not_to_contain_text(DESTINATION)
    show.tap()
    expect(card).to_contain_text(DESTINATION)
    layout()
    page.evaluate("""() => {
        Object.defineProperty(document, 'visibilityState', {value:'hidden', configurable:true});
        Object.defineProperty(document, 'hidden', {value:true, configurable:true});
        document.dispatchEvent(new Event('visibilitychange'));
        delete document.hidden;
        delete document.visibilityState;
    }""")
    expect(page.locator("body")).not_to_contain_text(DESTINATION)
    expect(show).to_have_attribute("aria-expanded", "false")
    paid.tap()
    expect(card).to_contain_text("только после фактического перевода")
    card.get_by_role("button", name="Отмена").tap()
    expect(paid).to_be_enabled()
    card.get_by_role("button", name="Отклонить", exact=True).tap()
    card.get_by_role("button", name="Отклонить заявку").tap()
    expect(page.get_by_text("Открытых заявок нет.")).to_be_visible()
    page.get_by_text("Последние закрытые заявки", exact=False).tap()
    expect(page.locator("article.adm-entry")).to_contain_text("Отклонена")
    assert actions == ["approve", "destination", "destination", "reject"]


def test_panel(browser, owner, width):
    context = browser.new_context(viewport=dict(width=width, height=800), reduced_motion="reduce",
                                  has_touch=True, is_mobile=True, service_workers="block")
    page = context.new_page()
    page.set_default_timeout(8000)
    page.add_init_script("window.Telegram={WebApp:{initData:'fixture',ready(){},expand(){}}}")
    errors, queries = [], []
    payout, actions = PAYOUT.copy(), []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    staff = [dict(telegram_id=101, role="owner", username="local_owner", can_invite=True),
             dict(telegram_id=102, role="admin", username="local_helper", can_invite=False)]

    def route_request(route):
        req = route.request
        if not req.url.startswith(BASE + "/"):
            return route.abort()
        url = urlsplit(req.url)
        path = url.path
        if not path.startswith("/api/") and req.method == "GET":
            return route.continue_()
        if path == "/api/public" and req.method == "GET":
            return route.fulfill(json={})
        if path == "/api/auth/admin" and req.method == "POST":
            assert req.post_data_json == dict(init_data="fixture")
            return route.fulfill(json=dict(token="local-only", user=dict(id=10, access=staff[0 if owner else 1])))
        assert req.headers.get("authorization") == "Bearer local-only"
        if owner and req.method == "GET" and path == "/api/admin/partners":
            return route.fulfill(json=payout_snapshot(payout))
        if owner and req.method == "GET" and path == "/api/admin/promo-codes":
            return route.fulfill(json={"items": []})
        if owner and req.method == "POST" and path.startswith(f"/api/admin/partner-payouts/{payout['id']}/"):
            action = path.rsplit("/", 1)[-1]
            actions.append(action)
            if action == "destination":
                assert payout["status"] == "approved" and req.post_data_json == dict(init_data="fixture")
                if actions.count(action) == 1:
                    return route.fulfill(status=403, json={"detail": "local-access-denied"})
                return route.fulfill(json=dict(id=payout["id"], method=payout["method"],
                                               amount=payout["amount"], requisites=DESTINATION))
            assert action in {"approve", "reject"}, action
            payout["status"] = "approved" if action == "approve" else "rejected"
            return route.fulfill(json=payout_snapshot(payout))
        if path == "/api/admin/directory" and req.method == "POST" and owner:
            query = req.post_data_json
            queries.append(query)
            if query.get("q") and sum(bool(q.get("q")) for q in queries) == 1:
                return route.fulfill(status=503, json={"detail": "local-retry"})
            rows = [PERSON, OTHER]
            if query.get("segment") == "named":
                rows = [PERSON]
            if query.get("language"):
                rows = [r for r in rows if r["language"] == query["language"]]
            if query.get("q"):
                rows = [r for r in rows if "@" + r["username"] == query["q"]]
            return route.fulfill(json=dict(total=len(rows), users=rows, before=0, after=0))
        if req.method == "GET":
            if path == "/api/admin/stats":
                return route.fulfill(json=STATS)
            if path == "/api/admin/stats/days":
                days = [dict(date=f"2026-04-0{i}", count=int(i in (1, 7))) for i in range(1, 8)]
                return route.fulfill(json=dict(days=days, channel="@local"))
            if path == "/api/admin/users" and not owner:
                assert parse_qs(url.query) == {"q": [HANDLE]}
                return route.fulfill(json=dict(users=[PERSON]))
            if path == "/api/admin/users/45":
                return route.fulfill(json=dict(PERSON, payments=[ORDER], email="x"*54 + "@example.test",
                                               **(FACTS if owner else {})))
            if path == "/api/admin/admins":
                return route.fulfill(json=dict(admins=staff))
            if path == "/api/admin/mail" and owner:
                return route.fulfill(json=dict(configured=True, provider="Gmail API", mask="e•••@example.test"))
            if path == "/api/admin/audit" and owner:
                return route.fulfill(json=dict(items=[dict(id=1, actor=101, target=45, action="premium.grant",
                                                            at=STAMP, detail="local-audit")]))
        if path == "/api/admin/mail/test" and owner and req.method == "POST":
            assert not req.post_data
            return route.fulfill(json=dict(accepted=True))
        # No financial, user, access or channel writes can escape the browser.
        errors.append((req.method, path))
        route.fulfill(status=403, json={})

    def layout():
        page.evaluate("document.fonts.ready")
        assert page.evaluate("innerWidth") == width
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert page.evaluate("""() => [...document.querySelectorAll('.adm :is(input, select, button)')]
           .every(e => {const r=e.getBoundingClientRect();return r.left >= -1 && r.right <= innerWidth+1})"""), width

    context.route("**/*", route_request)
    page.goto(BASE + "/admin")
    hero = page.locator(".adm-hero")
    expect(hero.locator("strong")).to_have_text("2")
    bars = page.locator(".adm-bars button")
    expect(bars).to_have_count(7)
    bars.first.tap()
    expect(bars.first).to_have_attribute("aria-pressed", "true")
    people = page.locator(".adm-person")
    search = page.locator(".adm-search input")
    filters = page.locator(".adm-filters select")
    if owner:
        expect(people).to_have_count(2)
        layout()
        hero.tap()
        expect(filters).to_have_count(2)
        expect(people).to_have_count(2)
        filters.first.select_option("named")
        expect(people).to_have_count(1)
        filters.last.select_option("fr")
        expect(people).to_have_count(1)
        layout()
    else:
        expect(hero).to_be_disabled()
        expect(people).to_have_count(0)
        page.locator(".adm-nav button").nth(1).tap()
        expect(search).to_be_visible()
        expect(filters).to_have_count(0)

    search.fill(HANDLE)
    page.locator(".adm-submit").tap()
    if owner:
        alert = page.locator(".adm-state[role=alert]")
        expect(alert).to_contain_text("local-retry")
        expect(people).to_have_count(0)
        alert.locator("button").tap()
    expect(people).to_have_count(1)
    expect(people).to_contain_text(HANDLE)
    if owner:
        assert queries[-1] == queries[-2] == dict(q=HANDLE, segment="named", language="fr")
    people.tap()
    expect(page.locator(".adm-profile")).to_contain_text(HANDLE)
    expect(page.locator(".adm-copy").filter(has_text=PERSON["public_id"])).to_be_visible()
    expect(page.locator(".adm-copy").filter(has_text=str(PERSON["telegram_id"]))).to_be_visible()
    page.locator(".adm details summary").tap()
    expect(page.locator(".adm details .adm-entry")).to_contain_text("199 Stars")
    layout()

    days = page.locator(".adm input[type=number]")
    cancel = page.locator(".adm .admin-choice")
    danger = page.locator(".adm-danger")
    if owner:
        expect(page.locator(".adm-entry").filter(has_text="Знакомство")).to_be_visible()
        days.fill("7")
        page.locator(".adm .admin-btn").tap()
        cancel.tap()
        danger.tap()
        confirm = page.locator(".adm .admin-btn")
        expect(confirm).to_be_disabled()
        page.get_by_placeholder(PERSON["public_id"]).fill(PERSON["public_id"])
        expect(confirm).to_be_enabled()
        cancel.tap()
        expect(danger).to_be_visible()
    else:
        expect(days).to_have_count(0)
        expect(danger).to_have_count(0)

    page.locator(".adm > button.adm-link").first.tap()
    expect(search).to_have_value(HANDLE)
    expect(people).to_have_count(1)
    if owner:
        expect(filters.first).to_have_value("named")
        expect(filters.last).to_have_value("fr")

    page.locator(".adm-head [aria-pressed]").tap()
    expect(page.locator("article.adm-entry")).to_have_count(2)
    if owner:
        expect(page.get_by_text("local-audit", exact=True)).to_be_visible()
        page.get_by_role("button", name="Отправить тестовое письмо").tap()
        expect(page.get_by_text("Почтовый сервис принял письмо.", exact=False)).to_be_visible()
        danger.tap()
        cancel.tap()
        expect(danger).to_be_enabled()
    else:
        expect(danger).to_have_count(0)
        expect(page.locator(".adm input")).to_have_count(0)
    layout()
    if owner:
        review_payout(page, actions, layout)
    else:
        expect(page.get_by_role("button", name="Партнёры", exact=True)).to_have_count(0)
    assert not errors, errors
    context.close()
    print("PASS admin panel", "owner" if owner else "helper", width, flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("google-chrome") or which("chromium"))
        for width in WIDTHS:
            test_panel(browser, True, width)
        test_panel(browser, False, 320)
        browser.close()
