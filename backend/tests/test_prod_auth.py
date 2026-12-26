import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from fastapi.testclient import TestClient

from app.config import get_settings
from app.security import sign_session, telegram_webhook_token

BOT = "123456:TEST_TOKEN"


def signed_init(*, user_id=4242, name="Аня", auth_date=None, start_param="", token=BOT):
    if auth_date is None:
        auth_date = int(time.time())
    user = json.dumps({"id": user_id, "first_name": name, "username": "anya"}, separators=(",", ":"), ensure_ascii=False)
    fields = {"auth_date": str(auth_date), "query_id": "AAE", "user": user}
    if start_param:
        fields["start_param"] = start_param
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def prod_client(tmp_path, monkeypatch, **env):
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("PUBLIC_DEMO", "false")
    monkeypatch.setenv("BOT_TOKEN", BOT)
    monkeypatch.setenv("APP_SECRET", "test-secret")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/yappo.db")
    monkeypatch.setenv("ROLLYPAY_API_KEY", "")
    monkeypatch.setenv("ROLLYPAY_TEST", "false")
    monkeypatch.setenv("WEBAPP_URL", "https://yappo-8jvt.onrender.com")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    from app import db as database
    from app.main import create_app

    database.reset_engine()
    app = create_app()
    return TestClient(app)


def test_production_rejects_demo_stale_and_bad_initdata_and_expired_session(tmp_path, monkeypatch):
    with prod_client(tmp_path, monkeypatch) as client:
        demo = client.post("/api/auth/demo", json={"device_id": "device"})
        assert demo.status_code == 404

        bad = client.post("/api/auth/telegram", json={"init_data": "auth_date=1&user=%7B%7D&hash=ab"})
        assert bad.status_code == 401

        stale = signed_init(auth_date=int(time.time()) - 90000)
        assert client.post("/api/auth/telegram", json={"init_data": stale}).status_code == 401

        future = signed_init(auth_date=int(time.time()) + 30)
        assert client.post("/api/auth/telegram", json={"init_data": future}).status_code == 200

        ok = client.post("/api/auth/telegram", json={"init_data": signed_init()})
        assert ok.status_code == 200
        token = ok.json()["token"]
        me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["name"] == "Аня"

        expired = sign_session(me.json()["id"], "test-secret", ttl_seconds=-10)
        assert client.get("/api/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

        calls = [
            ("get", "/api/me", None),
            ("post", "/api/onboarding", {"language": "fr", "mascot": "parrot", "daily_goal": 15, "timezone": "Europe/Moscow"}),
            ("patch", "/api/settings", {"reminder_time": "19:30"}),
            ("get", "/api/path", None),
            ("get", "/api/lessons/fr-1-vocab", None),
            ("post", "/api/lessons/fr-1-vocab/complete", {"mistakes": 0}),
            ("get", "/api/stories/fr-1-story", None),
            ("post", "/api/stories/fr-1-story/complete", {}),
            ("get", "/api/quests", None),
            ("get", "/api/scenes", None),
            ("post", "/api/chat", {"scene": "cafe", "text": "Hello"}),
            ("get", "/api/leaderboard", None),
            ("get", "/api/referrals", None),
            ("post", "/api/billing/checkout", {"plan": "month"}),
        ]
        for method, path, body in calls:
            kwargs = {"json": body} if body is not None else {}
            response = getattr(client, method)(path, **kwargs)
            assert response.status_code == 401, (path, response.status_code, response.text)
            assert response.status_code != 500

        missing = client.get("/api/lessons/no-such", headers={"Authorization": f"Bearer {token}"})
        assert missing.status_code == 404

        checkout = client.post(
            "/api/billing/checkout",
            json={"plan": "year"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert checkout.status_code == 200
        assert checkout.json()["available"] is False
        assert checkout.json()["message"] == "Оплата скоро заработает"

        cors = client.options(
            "/api/public",
            headers={"Origin": "https://yappo-8jvt.onrender.com", "Access-Control-Request-Method": "GET"},
        )
        assert cors.headers.get("access-control-allow-origin") == "https://yappo-8jvt.onrender.com"
        telegram = client.options(
            "/api/public",
            headers={"Origin": "https://web.telegram.org", "Access-Control-Request-Method": "GET"},
        )
        assert telegram.headers.get("access-control-allow-origin") == "https://web.telegram.org"
        foreign = client.options(
            "/api/public",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
        assert foreign.headers.get("access-control-allow-origin") in {None, ""}
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_partner_webapp_checks_its_own_bot_and_scopes_the_session(tmp_path, monkeypatch):
    partner = "12345:partner-fixture"
    url = "/api/partners/auth/telegram"
    with prod_client(tmp_path, monkeypatch, PARTNERS_BOT_TOKEN=partner) as client:
        data = signed_init(token=partner, user_id=77)
        assert client.post(url, json={"init_data": data}).status_code == 503
        client.app.state.partners_username = "ExamplePartnersBot"
        for invalid in ("", "user=77", signed_init(), data + "x",
                        signed_init(token=partner, auth_date=int(time.time()) - 1000)):
            assert client.post(url, json={"init_data": invalid}).status_code == 401
        login = client.post(url, json={"init_data": data})
        assert login.is_success
        auth = {"Authorization": "Bearer " + login.json()["token"]}
        assert client.get("/api/partners/me", headers=auth).status_code == 200
        assert client.get("/api/me", headers=auth).status_code == 401
        assert client.get("/api/admin/partners", headers=auth).status_code == 401
        assert client.post("/api/auth/telegram", json={"init_data": data}).status_code == 401
    get_settings.cache_clear()


def test_public_demo_opens_without_telegram(tmp_path, monkeypatch):
    with prod_client(tmp_path, monkeypatch, PUBLIC_DEMO="true") as client:
        blocked = client.post("/api/auth/demo", json={"device_id": "short"})
        assert blocked.status_code == 400
        demo = client.post("/api/auth/demo", json={"device_id": "browser-demo-1"})
        assert demo.status_code == 200, demo.text
        token = demo.json()["token"]
        me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        onboard = client.post(
            "/api/onboarding",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "language": "en",
                "mascot": "bunny",
                "daily_goal": 15,
                "reminder_time": "19:00",
                "timezone": "Europe/Moscow",
                "english_level": "start",
                "study_goal": "fun",
                "languages": ["en"],
                "placement_level": "start",
            },
        )
        assert onboard.status_code == 200, onboard.text
        assert onboard.json()["onboarded"] is True


def test_demo_guest_does_not_get_a_premium_trial(tmp_path, monkeypatch):
    with prod_client(tmp_path, monkeypatch, PUBLIC_DEMO="true") as client:
        demo = client.post("/api/auth/demo", json={"device_id": "browser-demo-1"})
        assert demo.status_code == 200, demo.text
        token = demo.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        trial = client.post("/api/trial", headers=headers)
        assert trial.status_code == 403
        me = client.get("/api/me", headers=headers)
        assert me.json()["premium"] is False
        assert me.json()["trial_used"] is False
        assert me.json()["is_guest"] is True


def test_telegram_webhooks_reject_an_unsigned_update(tmp_path, monkeypatch):
    class Sink:
        def __init__(self):
            self.fed = 0

        async def feed_update(self, bot, update):
            self.fed += 1

    bot_sink = Sink()
    admin_sink = Sink()
    monkeypatch.setattr("app.bot.get_bot", lambda: object())
    monkeypatch.setattr("app.bot.get_dispatcher", lambda: bot_sink)
    monkeypatch.setattr("app.admin_bot.get_admin_bot", lambda: object())
    monkeypatch.setattr("app.admin_bot.get_admin_dispatcher", lambda: admin_sink)
    with prod_client(tmp_path, monkeypatch, ADMIN_BOT_TOKEN="999:ADMIN") as client:
        assert client.post("/webhooks/telegram", json={"update_id": 1}).status_code == 403
        assert client.post("/admin-bot/webhook", json={"update_id": 1}).status_code == 403
        bot_token = telegram_webhook_token("test-secret", "bot")
        admin_token = telegram_webhook_token("test-secret", "admin")
        assert bot_token and bot_token != admin_token
        swapped = client.post(
            "/webhooks/telegram",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": admin_token},
        )
        assert swapped.status_code == 403
        accepted = client.post(
            "/webhooks/telegram",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": bot_token},
        )
        assert accepted.status_code == 200, accepted.text
        assert bot_sink.fed == 1
        admin_ok = client.post(
            "/admin-bot/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": admin_token},
        )
        assert admin_ok.status_code == 200, admin_ok.text
        assert admin_sink.fed == 1
        assert telegram_webhook_token("dev-only-change-me", "bot") == ""


def test_menu_button_and_start_keyboard_require_https(monkeypatch):
    monkeypatch.setenv("WEBAPP_URL", "https://yappo-8jvt.onrender.com")
    get_settings.cache_clear()
    from app.bot import menu_button, open_keyboard

    button = menu_button("https://yappo-8jvt.onrender.com")
    assert button is not None
    assert button.web_app.url == "https://yappo-8jvt.onrender.com"
    assert menu_button("http://localhost:5173") is None
    keyboard = open_keyboard()
    labels = [button.text for row in keyboard.inline_keyboard for button in row]
    assert labels == ["Открыть Yappo"]
    assert keyboard.inline_keyboard[0][0].web_app.url == button.web_app.url
    from app.bot import PUBLIC_COMMANDS, offer_keyboard

    commands = {c.command for c in PUBLIC_COMMANDS}
    assert {"pricing", "privacy", "terms", "support", "premium", "paysupport"} <= commands
    offers = [btn.text for row in offer_keyboard().inline_keyboard for btn in row]
    assert any("Stars" in label for label in offers)
    assert all("СБП" not in label for label in offers)
    from app.bot import pricing_text

    text = pricing_text()
    assert "199 Stars за 30 дней" in text
    assert "1999 Stars за 365 дней" in text
    assert "3 урока в день" in text
    assert "5 сообщений" in text
    assert "/pricing" in text
    assert "автопродления" in text
    get_settings.cache_clear()
