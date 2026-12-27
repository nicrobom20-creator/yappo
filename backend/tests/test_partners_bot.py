import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram import Bot
from aiogram.types import MenuButtonWebApp, WebAppInfo

from app import bot, partner_rules, partners_bot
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
        allowed_updates=["callback_query", "message"], drop_pending_updates=False)
    assert "rules" in {item.command for item in remote.set_my_commands.await_args.args[0]}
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
    rows = sent[0].reply_markup.inline_keyboard
    assert [row[0].web_app.url for row in rows if row[0].web_app] == [site + "/telegram", site]
    assert rows[-1][0].text == "Правила начислений"
    assert rows[-1][0].callback_data == partner_rules.RULES_CALLBACK
    for update, command in enumerate(("/start", "/cabinet", "/partner", "Привет"), start=10):
        msg["text"] = command
        assert client.post(path, headers=headers, json={"update_id": update, "message": msg}).is_success
        rows = sent[-1].reply_markup.inline_keyboard
        assert rows[0][0].web_app.url == (site + "/telegram" if command == "/cabinet" else site)
        assert {row[0].web_app.url for row in rows if row[0].web_app} == {site, site + "/telegram"}
        assert rows[-1][0].callback_data == partner_rules.RULES_CALLBACK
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


def test_partner_webhook_retries_until_rules_button_clicks_are_enabled(monkeypatch):
    cfg = Settings(partners_bot_token=DUMMY, public_base_url="https://school.example", bot_mode="webhook")
    app = SimpleNamespace(state=SimpleNamespace(partners_username=None))
    remote = AsyncMock()
    monkeypatch.setattr(partners_bot, "Bot", lambda token: remote)
    monkeypatch.setattr(partners_bot.asyncio, "sleep", AsyncMock())
    old = SimpleNamespace(url=cfg.public_base_url + partners_bot.PATH, allowed_updates=["message"])
    ready = SimpleNamespace(url=old.url, allowed_updates=["callback_query", "message"])
    remote.get_webhook_info.side_effect = [old, old, old, ready]
    remote.get_me.return_value = SimpleNamespace(username="ExamplePartnersBot")
    remote.get_chat_menu_button.return_value = MenuButtonWebApp(
        text="Сайт", web_app=WebAppInfo(url="https://school.example/partners"))
    asyncio.run(partners_bot.configure(app, cfg))
    assert app.state.partners_username == "ExamplePartnersBot" and app.state.partners_menu_verified
    assert remote.set_webhook.await_count == 2
    for call in remote.set_webhook.await_args_list:
        assert set(call.kwargs["allowed_updates"]) == {"message", "callback_query"}
        assert call.kwargs["drop_pending_updates"] is False


def test_rules_reached_from_both_bots_without_creating_logins(client, monkeypatch):
    from app import db
    from app.models import PartnerLogin

    state = client.app.state
    monkeypatch.setattr(get_settings(), "partners_bot_token", DUMMY)
    state.partners_username = "ExamplePartnersBot"
    state.partners_bot = Bot(token=DUMMY)
    state.partners_dispatcher = partners_bot.create_dispatcher("https://school.example")
    sent = []

    async def record(self, method, **kwargs):
        sent.append(method)

    monkeypatch.setattr(Bot, "__call__", record)
    person = {"id": 789, "is_bot": False, "first_name": "Аня"}
    message = {"message_id": 1, "date": 1700000000, "chat": {"type": "private", "id": 789}, "from": person}
    callback = {"id": "click", "chat_instance": "private", "from": person, "data": partner_rules.RULES_CALLBACK,
                "message": {**message, "from": {"id": 12345, "is_bot": True, "first_name": "Yappo"}}}
    headers = {"X-Telegram-Bot-Api-Secret-Token": telegram_webhook_token("test-secret", "partners")}

    def partner_event(i, **data):
        res = client.post(partners_bot.PATH, headers=headers, json={"update_id": i, **data})
        assert res.is_success

    partner_event(1, message={**message, "text": "/rules"})
    assert len(sent) == 1
    rules = sent[0].text
    assert rules == partner_rules.rules_text() and "#token=" not in rules
    assert sent[0].reply_markup.inline_keyboard[0][0].url == bot.SUPPORT_URL
    partner_event(2, callback_query=callback)
    assert sent[-2].callback_query_id == "click" and sent[-1].text == rules
    count = len(sent)
    group = {"type": "group", "id": -789}
    partner_event(3, message={**message, "text": "/rules", "chat": group})
    partner_event(4, callback_query={**callback, "message": {**message, "chat": group}})
    assert len(sent) == count
    with db.SessionLocal() as session:
        assert session.query(PartnerLogin).count() == 0

    async def learner_flow():
        learner = Bot(token="45678:local-test-only")
        dispatcher = bot.get_dispatcher()
        await dispatcher.feed_raw_update(learner, {"update_id": 5, "message": {**message, "text": "/partner"}})
        assert sent[-1].reply_markup.inline_keyboard[0][0].callback_data == partner_rules.RULES_CALLBACK
        await dispatcher.feed_raw_update(learner, {"update_id": 6, "callback_query": callback})
        assert sent[-2].callback_query_id == "click" and sent[-1].text == rules
        await dispatcher.feed_raw_update(learner, {"update_id": 7, "message": {**message, "text": "/partner_rules"}})
        assert sent[-1].text == rules

    asyncio.run(learner_flow())
    with db.SessionLocal() as session:
        assert session.query(PartnerLogin).count() == 1


def test_rules_reflect_the_current_offer_and_no_extra_penalty(monkeypatch):
    text = partner_rules.rules_text()
    assert all(term in text for term in (
        "50% чистой выручки", "первый запуск", "продлений", "14 дней", "1 000 ₽", "1-го и 15-го",
        "Тестовые платежи", "собственные покупки", "бонусы по промокоду", "один раз",
        "только комиссия за эту покупку", "из будущих начислений", "до ручной проверки",
        "фиктивные регистрации", "частые возвраты", "Отдельных штрафов нет", "Не отправляйте пароли", "@vraelstudio",
    ))
    settings = get_settings()
    monkeypatch.setattr(settings, "partner_share", "0.375")
    monkeypatch.setattr(settings, "partner_min_payout_rub", "2000.50")
    monkeypatch.setattr(settings, "partner_hold_days", 2)
    text = partner_rules.rules_text()
    assert all(term in text for term in ("37,5%", "2 000,5 ₽", "2 дня"))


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
