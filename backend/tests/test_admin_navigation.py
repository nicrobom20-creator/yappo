"""Private bot integration tests. Only the outgoing Telegram transport is mocked."""

import asyncio
from itertools import count
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from sqlalchemy import select

from app import admin_bot, stars
from app.config import get_settings
from app.models import Admin, AuditEntry, Partner, Payment, User


OWNER, HELPER, VISITOR = 51001, 51002, 51003


@pytest.fixture
def send(session, monkeypatch):
    monkeypatch.setattr(get_settings(), "owner_telegram_id", OWNER)
    monkeypatch.setattr(get_settings(), "webapp_url", "https://example.test")
    session.add(Admin(telegram_id=HELPER, can_invite=True))
    for n in range(1, 9):
        session.add(User(id=n, telegram_id=7700000000 + n, referral_code=f"R{n}", public_id=f"YP-AB{n:04}",
                         username=f"reader{n}", first_name="Аня\n<b> & Б\u202e" if n == 8 else f"Имя {n}",
                         email=f"reader{n}@example.test", language="fr", coins=37))
    session.flush()
    session.add(Payment(user_id=8, order_id="private-order", plan="month", currency="XTR", amount="199",
                        status="paid", method="stars", charge_id="private-charge", pay_url="private-url"))
    session.commit()

    transport = AsyncMock(return_value=True)
    bot = Bot(token="99999:local", session=transport)
    dispatcher = admin_bot.get_admin_dispatcher()
    seq = count(1)

    def send_update(value, *, actor=OWNER, chat_id=None, inline=False):
        transport.reset_mock()
        uid = next(seq)
        sender = {"id": actor, "first_name": "Test", "is_bot": False}
        chat_id = actor if chat_id is None else chat_id
        message = {"message_id": uid, "date": 1700000000,
                   "chat": {"id": chat_id, "type": "group" if chat_id < 0 else "private"}}
        if value.startswith(("ad:", "pa:", "pp:")):
            query = {"id": str(uid), "from": sender, "data": value, "chat_instance": "test"}
            if inline:
                query["inline_message_id"] = "inline"
            else:
                query["message"] = message
            update = {"callback_query": query}
        else:
            update = {"message": {**message, "from": sender, "text": value}}
        asyncio.run(dispatcher.feed_raw_update(bot, {"update_id": uid, **update}))
        return [call.args[1] for call in transport.await_args_list]

    return send_update


def _screen(send, value, **kwargs):
    requests = send(value, **kwargs)
    if value.startswith(("ad:", "pa:")):
        ack, result = requests
        assert isinstance(ack, AnswerCallbackQuery) and not ack.show_alert
        assert isinstance(result, EditMessageText)
    else:
        result, = requests
        assert isinstance(result, SendMessage) and result.protect_content
    assert result.parse_mode == "HTML" and len(result.text) < 4096
    return result


def _buttons(view):
    payloads = [btn.callback_data for row in view.reply_markup.inline_keyboard for btn in row if btn.callback_data]
    assert all(len(data.encode()) <= 64 for data in payloads)
    return payloads


def test_private_chat_and_authorization_checked_before_any_data(send, session):
    assert send("/users", chat_id=-300) == []
    assert send("/deleteuser 2 YP-AB0002", chat_id=HELPER) == []
    assert session.get(User, 2)
    for context in ({"chat_id": -300}, {"chat_id": HELPER}, {"inline": True}):
        ack, = send("ad:list:all:0", **context)
        assert isinstance(ack, AnswerCallbackQuery) and "личный чат" in ack.text
    for value in ("/users", "@reader8", "ad:user:8:all:0"):
        refusal, = send(value, actor=VISITOR)
        assert refusal.text == admin_bot.REFUSAL


def test_menu_registrations_back_to_same_page_and_filters(send):
    home = _screen(send, "/start")
    assert home.reply_markup.inline_keyboard[0][0].web_app.url == "https://example.test/admin"
    assert {"ad:list:all:0", "ad:stats", "ad:list:today:0", "ad:audit"} <= set(_buttons(home))
    first = _screen(send, "ad:list:all:0")
    assert first.text == _screen(send, "/users").text
    assert "@reader8" in first.text and "@reader3" in first.text and "@reader2" not in first.text
    assert "Аня &lt;b&gt; &amp; Б" in first.text and "\u202e" not in first.text
    assert "@example.test" not in first.text
    assert "ad:list:all:3" in _buttons(first)
    second = _screen(send, "ad:list:all:3")
    assert "@reader2" in second.text and "@reader3" not in second.text
    assert "ad:user:1:all:3" in _buttons(second)
    card = _screen(send, "ad:user:1:all:3")
    assert "@reader1" in card.text and "ad:list:all:3" in _buttons(card)
    assert "ad:list:all:-2" in _buttons(second)
    assert _screen(send, "ad:list:all:-2").text == first.text
    assert "ad:filters" in _buttons(first)
    filters = _screen(send, "ad:filters")
    assert "ad:list:premium:0" in _buttons(filters)
    assert "никого" in _screen(send, "ad:list:premium:0").text
    assert _screen(send, "ad:home").text == home.text
    assert _screen(send, "/today").text == _screen(send, "ad:list:today:0").text
    assert "199 Stars" in _screen(send, "/stats").text
    assert "Журнал" in _screen(send, "/audit").text


def test_direct_lookup_escapes_html_and_keeps_currencies_separate(send):
    for query in ("@ReaDer8", "yp-ab0008", "7700000008", "/find reader8@example.test", "ad:user:8:all:0"):
        text = _screen(send, query).text
        assert "@reader8" in text and "Аня &lt;b&gt; &amp; Б" in text and "\u202e" not in text
        assert "Монеты · 37" in text and "199 Stars" in text and "199 ₽" not in text
        assert "private-" not in text
    assert "/find" in _screen(send, "ad:find").text
    assert "совпадения нет" in send("/find @reader")[0].text


def test_invited_admin_has_limited_views_and_revocation_takes_effect(send, session, monkeypatch):
    refund = AsyncMock()
    monkeypatch.setattr(stars, "refund_stars_charge", refund)
    home = _screen(send, "/start", actor=HELPER)
    assert "/addadmin" in home.text and "/refund" not in home.text
    assert set(_buttons(home)) == {"ad:stats", "ad:find"}
    basic = _screen(send, "@reader8", actor=HELPER)
    assert "Монеты" not in basic.text and "Покупки" not in basic.text
    for value in ("/users", "/audit", "/refund private-charge", "/deleteuser 1 YP-AB0001", "/premium 1 5",
                  "ad:user:8:all:0", "ad:list:all:0", "ad:filters", "ad:audit"):
        refusal, = send(value, actor=HELPER)
        assert "владел" in refusal.text and "reader" not in refusal.text
    refund.assert_not_awaited()
    assert session.get(User, 1).premium_until is None
    session.delete(session.scalar(select(Admin).where(Admin.telegram_id == HELPER)))
    session.commit()
    assert send("ad:stats", actor=HELPER)[0].text == admin_bot.REFUSAL


def test_expired_buttons_are_acknowledged_without_editing_messages(send):
    for value in ("ad:old", "ad:list:missing:0", "ad:user:1:all:2147483648", "ad:user:404:all:0"):
        ack, = send(value)
        assert isinstance(ack, AnswerCallbackQuery) and ack.show_alert and ack.text


def test_payout_buttons_require_separate_owner_confirmation(send, session):
    from datetime import datetime
    from app.models import PartnerAccrual, PartnerPayout

    account = Partner(user_id=1, channel="Example", status="active")
    session.add(account)
    session.flush()
    request = PartnerPayout(partner_id=account.id, amount="1100.00", method="sbp", requisites="+70000001234")
    session.add_all((request, PartnerAccrual(order_id="sale", partner_id=account.id, user_id=2,
                                           share="1100.00", hold_until=datetime(2020, 1, 1))))
    session.commit()
    key = request.id
    assert send(f"pp:ok:{key}", actor=HELPER)[0].show_alert
    assert send(f"pp:done:{key}")[0].show_alert
    _, first = send(f"pp:ok:{key}")
    assert f"pp:paid:{key}" in _buttons(first)
    assert request.requisites not in str(first)
    for action in ("paid", "back", "paid"):
        ack, markup = send(f"pp:{action}:{key}")
        if action == "paid":
            assert ack.show_alert and f"pp:done:{key}" in _buttons(markup)
        session.refresh(request)
        assert request.status == "approved"
    assert send(f"pp:done:{key}", actor=HELPER)[0].show_alert
    send(f"pp:done:{key}")
    session.refresh(request)
    assert request.status == "paid"
    assert send(f"pp:done:{key}")[0].show_alert
    assert session.query(AuditEntry).filter_by(action="payout.paid").count() == 1


def test_delete_requires_correct_account_code_and_audits_once(send, session):
    for value in ("/deleteuser 2", "/deleteuser 2 YP-AB0001", "/deleteuser 2 YP-AB0002 extra"):
        prompt, = send(value)
        assert prompt.protect_content and "/deleteuser 2 YP-AB0002" in prompt.text
        assert session.get(User, 2)
    assert "удалён" in send("/deleteuser 2 YP-AB0002")[0].text
    assert "не найден" in send("/deleteuser 2 YP-AB0002")[0].text
    assert "финансовая" in send("/deleteuser 8 YP-AB0008")[0].text
    assert session.get(User, 2) is None and session.get(User, 8)
    audit = session.scalars(select(AuditEntry).where(AuditEntry.action == "user.delete")).one()
    assert audit.actor == OWNER and audit.target == 2
    assert "user.delete" in _screen(send, "ad:audit").text

def test_private_partner_queue_reviews_latest_application(send, session):
    assert "Открытых заявок нет" in _screen(send, "/applications").text
    for n in range(1, 9):
        session.add(Partner(id=n, user_id=n, channel=f"Канал {n} <тест>", email=f"private{n}@example.test",
                            status="rejected" if n == 7 else "pending", application_number=2 if n == 8 else 1))
    session.commit()
    assert "ad:applications" in _buttons(_screen(send, "/start"))
    for value in ("/applications", "ad:applications", "pa:view:8:2", "pa:ok:8:2"):
        denied, = send(value, actor=HELPER)
        assert "владел" in denied.text and "Канал" not in denied.text
    first = _screen(send, "/applications")
    assert first.text == _screen(send, "ad:applications").text
    assert "Канал 8 &lt;тест&gt;" in first.text and "повторная" in first.text
    assert "Канал 7" not in first.text and "@example" not in first.text
    assert "ad:applications:2" in _buttons(first)
    last = _screen(send, "ad:applications:2")
    assert "Канал 1 " in last.text and "Канал 2 " not in last.text
    assert "pa:view:8:2" in _buttons(first)
    old, = send("pa:view:8:1")
    assert old.show_alert and "версию" in old.text
    card = _screen(send, "pa:view:8:2")
    assert "private8@example.test" in card.text and "pa:ok:8:2" in _buttons(card)
    done = _screen(send, "pa:ok:8:2")
    assert "Одобрена" in done.text and _buttons(done) == ["ad:applications"]
    assert "Канал 8" not in _screen(send, "ad:applications").text


def test_admin_webhook_restores_callbacks_even_if_menu_fails(monkeypatch, caplog):
    from types import SimpleNamespace
    from app import main

    monkeypatch.delenv("YAPPO_TESTING", raising=False)
    cfg = SimpleNamespace(admin_bot_token="901:fixture", bot_token="902:fixture", partners_bot_token="903:fixture",
                          public_base_url="https://local.test", app_secret="fixture-secret", bot_mode="webhook")
    monkeypatch.setattr(main, "get_settings", lambda: cfg)
    remote = AsyncMock()
    webhook = "https://local.test/admin-bot/webhook"
    remote.get_webhook_info.side_effect = [
        SimpleNamespace(url=webhook, allowed_updates=["message"]),
        SimpleNamespace(url=webhook, allowed_updates=["message", "callback_query"]),
    ]
    remote.set_my_commands.side_effect = RuntimeError("sensitive exception omitted")
    monkeypatch.setattr(admin_bot, "get_admin_bot", lambda: remote)
    monkeypatch.setattr(admin_bot, "menu_button", lambda: "panel")
    monkeypatch.setattr(main.asyncio, "sleep", AsyncMock())
    app = SimpleNamespace(state=SimpleNamespace())
    asyncio.run(main._configure_admin_bot(app))
    assert app.state.admin_webhook_verified is True
    assert remote.set_webhook.await_count == 2
    for call in remote.set_webhook.await_args_list:
        assert call.args == (webhook,)
        assert set(call.kwargs["allowed_updates"]) == {"message", "callback_query"}
        assert call.kwargs["drop_pending_updates"] is False
        assert call.kwargs["secret_token"]
    remote.set_chat_menu_button.assert_awaited_once()
    assert "sensitive exception" not in caplog.text
    cfg.admin_bot_token = cfg.partners_bot_token
    asyncio.run(main._configure_admin_bot(app))
    assert app.state.admin_webhook_verified is False
    assert remote.set_webhook.await_count == 2


def test_delete_preserves_dependent_records_and_history(send, session):
    from app.models import OwnedItem

    item = OwnedItem(user_id=3, item_id="test-item")
    session.add(item)
    session.commit()
    refusal, = send("/deleteuser 3 YP-AB0003")
    assert "связанные записи" in refusal.text
    assert session.get(User, 3) and session.get(OwnedItem, item.id)
    assert session.scalar(select(AuditEntry).where(AuditEntry.action == "user.delete")) is None
