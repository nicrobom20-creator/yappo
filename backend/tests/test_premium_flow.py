import asyncio
import logging
from datetime import datetime, timedelta

from app.config import Settings
from app.models import Payment, User
from app.payments import event_from_status, telegram_return_url
from app.premium_reminders import claim_reminder, due_reminders
from app.premium_text import premium_snapshot, reminder_kind, reminder_text, ru_days, ru_hours
from app.services import DEMO_ID_BASE, serialize_user, sync_checkout

NOW = datetime(2026, 12, 12, 8, 0, 0)
TZ = "Europe/Moscow"


def test_russian_plurals():
    assert ru_days(1) == "1 день"
    assert ru_days(2) == "2 дня"
    assert ru_days(4) == "4 дня"
    assert ru_days(5) == "5 дней"
    assert ru_days(11) == "11 дней"
    assert ru_days(21) == "21 день"
    assert ru_days(22) == "22 дня"
    assert ru_hours(1) == "1 час"
    assert ru_hours(2) == "2 часа"
    assert ru_hours(5) == "5 часов"
    assert ru_hours(11) == "11 часов"
    assert ru_hours(21) == "21 час"


def test_countdown_uses_days_then_hours():
    until = NOW + timedelta(days=12, hours=3)
    snap = premium_snapshot(until, NOW, TZ)
    assert snap["days_left"] == 12
    assert snap["hours_left"] is None
    assert snap["premium_left"] == "осталось 12 дней"
    assert snap["premium_until_label"]
    soon = NOW + timedelta(hours=5)
    hours = premium_snapshot(soon, NOW, TZ)
    assert hours["days_left"] == 0
    assert hours["hours_left"] == 5
    assert hours["premium_left"] == "осталось 5 часов"
    one = premium_snapshot(NOW + timedelta(hours=1), NOW, TZ)
    assert one["premium_left"] == "осталось 1 час"


def test_reminder_days_and_no_repeat_after_extension(session):
    user = _person(session, 501)
    user.premium_until = datetime(2026, 12, 15, 15, 0, 0)
    session.commit()
    assert reminder_kind(NOW, user.premium_until, TZ) == "d3"
    assert "три дня" in reminder_text("d3")
    assert reminder_kind(NOW, datetime(2026, 12, 14, 15, 0, 0), TZ) == "d2"
    assert reminder_kind(NOW, datetime(2026, 12, 13, 15, 0, 0), TZ) == "d1"
    ended_now = datetime(2026, 12, 15, 16, 0, 0)
    ended_until = datetime(2026, 12, 15, 15, 0, 0)
    assert reminder_kind(ended_now, ended_until, TZ) == "ended"
    assert "закончился" in reminder_text("ended")
    assert reminder_kind(datetime(2026, 12, 15, 6, 0, 0), ended_until, TZ) is None
    assert reminder_kind(NOW, datetime(2026, 12, 22, 15, 0, 0), TZ) is None

    due = due_reminders(session, NOW)
    assert [(item[0].id, item[1]) for item in due] == [(user.id, "d3")]
    assert claim_reminder(session, user, "d3") is True
    assert claim_reminder(session, user, "d3") is False
    assert due_reminders(session, NOW) == []

    user.premium_until = datetime(2026, 12, 22, 15, 0, 0)
    session.commit()
    assert due_reminders(session, NOW) == []


def test_demo_guest_is_not_reminded(session):
    guest = _person(session, DEMO_ID_BASE + 9)
    guest.premium_until = datetime(2026, 12, 15, 15, 0, 0)
    session.commit()
    assert due_reminders(session, NOW) == []


def test_completed_test_payment_without_test_flag_grants(session, monkeypatch, caplog):
    from app.config import get_settings
    import app.payments as payments

    monkeypatch.setenv("ROLLYPAY_API_KEY", "test-key")
    monkeypatch.setenv("BOT_TOKEN", "")
    get_settings.cache_clear()
    user = _person(session, 8801)
    payment = _bill(session, user, "yp-done", "pay_done")

    async def fake_fetch(payment_id, settings):
        return {
            "payment_id": payment_id,
            "order_id": "yp-done",
            "status": "completed",
            "amount": "199.00",
            "payment_currency": "RUB",
            "environment": "sandbox",
        }

    monkeypatch.setattr(payments, "fetch_rollypay_payment", fake_fetch)
    event = event_from_status(
        {"status": "completed", "amount": "199.00", "payment_currency": "RUB", "environment": "sandbox", "order_id": "yp-done"},
        payment,
    )
    assert event["event_type"] == "payment.paid"
    assert event["test"] is True
    caplog.set_level(logging.INFO, logger="yappo.payments")
    state = asyncio.run(payments.reconcile_payment(session, payment, get_settings()))
    assert state == "paid"
    session.refresh(user)
    assert user.premium_until is not None
    assert "payment_id=pay_done" in caplog.text
    assert "rollypay_status=completed" in caplog.text
    assert "result=paid" in caplog.text
    body = serialize_user(session, user)
    assert body["days_left"] is not None
    assert body["premium_until"]
    assert body["is_guest"] is False


def test_guest_sync_does_not_grant(session, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("ROLLYPAY_API_KEY", "test-key")
    get_settings.cache_clear()
    guest = _person(session, DEMO_ID_BASE + 4)
    _bill(session, guest, "yp-guest", "pay_guest")

    async def boom(payment_id, settings):
        raise AssertionError("guest must not ask RollyPay")

    monkeypatch.setattr("app.payments.fetch_rollypay_payment", boom)
    result = asyncio.run(sync_checkout(session, guest))
    assert result["state"] == "guest"
    assert result["message"] == "Оплата получена, вернитесь в бот."
    session.refresh(guest)
    assert guest.premium_until is None


def test_sync_applies_every_pending_payment(session, monkeypatch):
    from app.config import get_settings
    import app.payments as payments

    monkeypatch.setenv("ROLLYPAY_API_KEY", "test-key")
    monkeypatch.setenv("BOT_TOKEN", "")
    get_settings.cache_clear()
    user = _person(session, 8802)
    _bill(session, user, "yp-a", "pay_a")
    _bill(session, user, "yp-b", "pay_b")

    async def fake_fetch(payment_id, settings):
        order = "yp-a" if payment_id == "pay_a" else "yp-b"
        return {
            "payment_id": payment_id,
            "order_id": order,
            "status": "success",
            "amount": "199.00",
            "payment_currency": "RUB",
            "environment": "test",
        }

    monkeypatch.setattr(payments, "fetch_rollypay_payment", fake_fetch)
    result = asyncio.run(sync_checkout(session, user))
    assert result["state"] == "paid"
    session.refresh(user)
    assert user.premium_until is not None
    statuses = {row.order_id: row.status for row in session.query(Payment).filter_by(user_id=user.id)}
    assert statuses == {"yp-a": "paid", "yp-b": "paid"}


def test_return_url_falls_back_to_bot_start():
    plain = Settings(bot_username="YappoLang_Bot", webapp_short_name="")
    assert telegram_return_url(plain, "paid") == "https://t.me/YappoLang_Bot?start=paid"
    assert telegram_return_url(plain, "fail") == "https://t.me/YappoLang_Bot?start=fail"
    named = Settings(bot_username="@YappoLang_Bot", webapp_short_name="play")
    assert telegram_return_url(named, "paid") == "https://t.me/YappoLang_Bot/play?startapp=paid"


def _person(session, telegram_id):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"p{telegram_id}",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        timezone=TZ,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _bill(session, user, order_id, payment_id):
    payment = Payment(
        user_id=user.id,
        order_id=order_id,
        plan="month",
        amount="199.00",
        currency="RUB",
        status="pending",
        payment_id=payment_id,
        is_test=True,
        days=30,
    )
    session.add(payment)
    session.commit()
    return payment
