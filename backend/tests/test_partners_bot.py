import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram import Bot
from aiogram.types import MenuButtonWebApp, WebAppInfo

from app import partners_bot
from app.config import get_settings, Settings
from app.security import telegram_webhook_token

DUMMY = "12345:loopback-test-only"


def test_partner_secret_names(monkeypatch):
    monkeypatch.delenv("PARTNERS_BOT_TOKEN", raising=False)
    monkeypatch.setenv("YAPPO_PARTNERS_BOT_TOKEN", DUMMY)
    assert Settings().partners_bot_token == DUMMY
    monkeypatch.setenv("PARTNERS_BOT_TOKEN", "render-config")
    assert Settings().partners_bot_token == "render-config"
    assert "render-config" not in repr(Settings())


def test_configure_partners_bot_preserves_other_webhook(monkeypatch):
    state = SimpleNamespace(partners_username=None)
    app = SimpleNamespace(state=state)
    cfg = Settings(partners_bot_token=DUMMY, public_base_url="https://school.example/", bot_mode="webhook")
    remote = AsyncMock()
    monkeypatch.setattr(partners_bot, "Bot", lambda token: remote)
    remote.get_webhook_info.return_value = SimpleNamespace(url="https://other.example/webhook")
    asyncio.run(partners_bot.configure(app, cfg))
    assert state.partners_username is None
    remote.set_webhook.assert_not_awaited()
    remote.set_chat_menu_button.assert_not_awaited()
    menu = MenuButtonWebApp(text="Сайт", web_app=WebAppInfo(url="https://school.example/partners"))
    remote.get_chat_menu_button.return_value = menu
    remote.get_webhook_info.side_effect = [
        SimpleNamespace(url=""), SimpleNamespace(url="https://school.example/webhooks/partners")]
    remote.get_me.return_value = SimpleNamespace(username="ExamplePartnersBot")
    asyncio.run(partners_bot.configure(app, cfg))
    remote.set_webhook.assert_awaited_once_with(
        "https://school.example/webhooks/partners", secret_token=telegram_webhook_token(cfg.app_secret, "partners"),
        allowed_updates=["message"], drop_pending_updates=False)
    assert state.partners_username == "ExamplePartnersBot"
    remote.set_chat_menu_button.assert_awaited_once_with(menu_button=menu)
    assert state.partners_menu_verified
    assert remote.get_webhook_info.await_count == 3
    cfg.bot_token = DUMMY
    asyncio.run(partners_bot.configure(app, cfg))
    assert remote.get_webhook_info.await_count == 3


def test_private_partner_login_and_scoped_session(client, monkeypatch):
    from app import db
    from app.models import PartnerLogin

    monkeypatch.setenv("PARTNERS_BOT_TOKEN", DUMMY)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://school.example/")
    get_settings.cache_clear()
    state = client.app.state
    state.partners_username = "ExamplePartnersBot"
    state.partners_bot = Bot(token=DUMMY)
    state.partners_dispatcher = partners_bot.create_dispatcher()
    sent = []

    async def record(self, method, **kwargs):
        sent.append(method)

    monkeypatch.setattr(Bot, "__call__", record)
    assert client.get("/api/partners/offer").json()["partners_bot_username"] == "ExamplePartnersBot"
    path = "/webhooks/partners"
    header = "X-Telegram-Bot-Api-Secret-Token"
    headers = {header: telegram_webhook_token("test-secret", "partners")}
    for scope in ("bot", "admin"):
        assert client.post(path, headers={header: telegram_webhook_token("test-secret", scope)}, json={}).status_code == 403
    assert client.post(path, headers=headers, json={}).status_code == 400
    msg = {"message_id": 1, "date": 1700000000, "chat": {"type": "group", "id": -123},
           "from": {"id": 789, "is_bot": False, "first_name": "Аня"}, "text": "/start partner"}
    assert client.post(path, headers=headers, json={"update_id": 1, "message": msg}).is_success
    assert not sent
    msg["chat"] = {"type": "private", "id": 789}
    assert client.post(path, headers=headers, json={"update_id": 2, "message": msg}).is_success
    assert len(sent) == 1 and "#token=" not in sent[0].text
    site = "https://school.example/partners"
    assert [row[0].web_app.url for row in sent[0].reply_markup.inline_keyboard] == [site + "/telegram", site]
    for update, command in enumerate(("/start", "/cabinet", "/partner", "Привет"), start=10):
        msg["text"] = command
        assert client.post(path, headers=headers, json={"update_id": update, "message": msg}).is_success
        rows = sent[-1].reply_markup.inline_keyboard
        assert rows[0][0].web_app.url == (site + "/telegram" if command == "/cabinet" else site)
        assert {row[0].web_app.url for row in rows} == {site, site + "/telegram"}
    with db.SessionLocal() as session:
        assert session.query(PartnerLogin).count() == 0
    msg["text"] = "/link"
    assert client.post(path, headers=headers, json={"update_id": 20, "message": msg}).is_success
    assert "/partners/enter#token=" in sent[-1].text
    with db.SessionLocal() as session:
        assert session.query(PartnerLogin).count() == 1
    token = sent[-1].text.split("#token=")[1]
    result = client.post("/api/partners/auth/link", json={"token": token})
    assert result.status_code == 200
    assert client.post("/api/partners/auth/link", json={"token": token}).status_code == 401
    auth = {"Authorization": "Bearer " + result.json()["token"]}
    assert client.get("/api/partners/me", headers=auth).status_code == 200
    assert client.get("/api/me", headers=auth).status_code == 401
    assert client.get("/api/admin/partners", headers=auth).status_code == 401
    msg["text"] = "/partner English Daily"
    assert client.post(path, headers=headers, json={"update_id": 3, "message": msg}).is_success
    # A public chat command alone must not create an account without credentials.
    assert "пароль" in sent[-1].text
    assert sent[-1].reply_markup.inline_keyboard[0][0].web_app.url == site + "/telegram"
    assert client.get("/api/partners/me", headers=auth).json()["status"] == ""
    get_settings.cache_clear()


def test_same_service_retains_existing_partner_webhook(monkeypatch, client):
    state = SimpleNamespace(partners_username=None)
    cfg = Settings(partners_bot_token=DUMMY, public_base_url="https://school.example/", bot_mode="webhook")
    remote = AsyncMock()
    monkeypatch.setattr(partners_bot, "Bot", lambda token: remote)
    url = "https://school.example/partners-bot/webhook"
    remote.get_webhook_info.return_value = SimpleNamespace(url=url)
    remote.get_chat_menu_button.return_value = MenuButtonWebApp(
        text="Сайт", web_app=WebAppInfo(url="https://school.example/partners"))
    remote.get_me.return_value = SimpleNamespace(username="ExamplePartnersBot")
    asyncio.run(partners_bot.configure(SimpleNamespace(state=state), cfg))
    assert state.partners_username == "ExamplePartnersBot"
    assert remote.set_webhook.await_args.args[0] == url
    assert client.post("/partners-bot/webhook", json={}).status_code == 403
