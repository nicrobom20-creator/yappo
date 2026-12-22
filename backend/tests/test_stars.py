from datetime import datetime, timedelta, timezone

import pytest

from app.models import Payment, User
from app.security import sign_session
from app.stars import SUBSCRIPTION_PERIOD, apply_stars_success, validate_stars_pre_checkout

NOW = datetime(2026, 6, 1, 12, 0, 0)


def _user(session, telegram_id=501, **extra):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"st{telegram_id}",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        timezone="Europe/Moscow",
        **extra,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _invoice(session, user, plan="month", amount="150", status="pending"):
    payment = Payment(
        user_id=user.id,
        order_id=f"yp_{user.id}_{plan}_test",
        plan=plan,
        amount=amount,
        currency="XTR",
        status=status,
        is_test=False,
        days=30 if plan == "month" else 365,
        method="stars",
    )
    session.add(payment)
    session.commit()
    return payment


def test_pre_checkout_rejects_a_foreign_or_broken_invoice(session):
    owner = _user(session, 501)
    other = _user(session, 502)
    payment = _invoice(session, owner)
    ok, _ = validate_stars_pre_checkout(
        session, telegram_id=owner.telegram_id, currency="XTR", total_amount=150, payload=payment.order_id,
    )
    assert ok is True
    bad_user, user_error = validate_stars_pre_checkout(
        session, telegram_id=other.telegram_id, currency="XTR", total_amount=150, payload=payment.order_id,
    )
    assert bad_user is False
    assert "другому" in user_error
    bad_amount, amount_error = validate_stars_pre_checkout(
        session, telegram_id=owner.telegram_id, currency="XTR", total_amount=149, payload=payment.order_id,
    )
    assert bad_amount is False
    assert "Сумма" in amount_error
    bad_currency, _ = validate_stars_pre_checkout(
        session, telegram_id=owner.telegram_id, currency="RUB", total_amount=150, payload=payment.order_id,
    )
    assert bad_currency is False
    missing, _ = validate_stars_pre_checkout(
        session, telegram_id=owner.telegram_id, currency="XTR", total_amount=150, payload="nope",
    )
    assert missing is False
    payment.status = "error"
    session.commit()
    closed, closed_error = validate_stars_pre_checkout(
        session, telegram_id=owner.telegram_id, currency="XTR", total_amount=150, payload=payment.order_id,
    )
    assert closed is False
    assert "закрыт" in closed_error


def test_success_is_idempotent_and_a_renewal_follows_the_expiration(session):
    user = _user(session, 601)
    payment = _invoice(session, user)
    assert user.premium_until is None
    first = apply_stars_success(
        session,
        telegram_id=user.telegram_id,
        charge_id="charge-1",
        payload=payment.order_id,
        total_amount=150,
        currency="XTR",
        is_first_recurring=True,
        expiration=int(datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc).timestamp()),
        now=NOW,
    )
    assert first == "ok"
    session.refresh(user)
    until = user.premium_until
    assert until == datetime(2026, 7, 1, 12, 0)
    again = apply_stars_success(
        session,
        telegram_id=user.telegram_id,
        charge_id="charge-1",
        payload=payment.order_id,
        total_amount=150,
        currency="XTR",
        is_recurring=True,
        expiration=int(datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc).timestamp()),
        now=NOW,
    )
    assert again == "duplicate"
    session.refresh(user)
    assert user.premium_until == until
    renewal = apply_stars_success(
        session,
        telegram_id=user.telegram_id,
        charge_id="charge-2",
        payload=payment.order_id,
        total_amount=150,
        currency="XTR",
        is_recurring=True,
        expiration=int(datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc).timestamp()),
        now=NOW + timedelta(days=20),
    )
    assert renewal == "ok"
    session.refresh(user)
    assert user.premium_until == datetime(2026, 8, 1, 12, 0)


def test_year_is_a_one_time_extension(session):
    user = _user(session, 602)
    payment = _invoice(session, user, plan="year", amount="1500")
    status = apply_stars_success(
        session,
        telegram_id=user.telegram_id,
        charge_id="year-1",
        payload=payment.order_id,
        total_amount=1500,
        currency="XTR",
        now=NOW,
    )
    assert status == "ok"
    session.refresh(user)
    assert user.premium_until == NOW + timedelta(days=365)
    refused = apply_stars_success(
        session,
        telegram_id=999,
        charge_id="year-2",
        payload=payment.order_id,
        total_amount=1500,
        currency="XTR",
        now=NOW,
    )
    assert refused == "rejected"
    session.refresh(user)
    assert user.premium_until == NOW + timedelta(days=365)


@pytest.mark.parametrize("override,monthly,yearly", [(False, 199, 1999), (True, 180, 1600)])
def test_invoice_link_does_not_grant_premium_and_prices_match(client, monkeypatch, override, monthly, yearly):
    from app.config import get_settings
    from app.db import SessionLocal

    monkeypatch.setenv("BOT_TOKEN", "test-token")
    for key, amount in [("STARS_PRICE_MONTH", monthly), ("STARS_PRICE_YEAR", yearly)]:
        if override:
            monkeypatch.setenv(key, str(amount))
        else:
            monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()
    seen = {}

    async def fake_api(token, method, payload):
        seen["token"] = token
        seen["method"] = method
        seen["payload"] = payload
        return {"ok": True, "result": "https://t.me/$yappo"}

    monkeypatch.setattr("app.stars.telegram_api", fake_api)
    db = SessionLocal()
    user = User(
        telegram_id=701,
        referral_code="st701",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = sign_session(user.id, "test-secret")
    db.close()
    headers = {"Authorization": f"Bearer {token}"}
    prices = client.get("/api/payments/stars/prices")
    assert prices.status_code == 200
    assert prices.json() == {"month": monthly, "year": yearly}
    before = client.get("/api/me", headers=headers)
    assert before.json()["premium"] is False
    month = client.post("/api/payments/stars/invoice", headers=headers, json={"plan": "month"})
    assert month.status_code == 200, month.text
    assert month.json() == {"invoice_link": "https://t.me/$yappo", "order_id": seen["payload"]["payload"]}
    assert seen["method"] == "createInvoiceLink"
    assert seen["token"] == "test-token"
    assert seen["payload"]["currency"] == "XTR"
    assert seen["payload"]["provider_token"] == ""
    assert seen["payload"]["prices"] == [{"label": "Yappo Premium · месяц", "amount": monthly}]
    assert seen["payload"]["subscription_period"] == SUBSCRIPTION_PERIOD
    assert "отмен" not in seen["payload"]["description"].lower()
    still = client.get("/api/me", headers=headers)
    assert still.json()["premium"] is False
    year = client.post("/api/payments/stars/invoice", headers=headers, json={"plan": "year"})
    assert year.status_code == 200
    assert "subscription_period" not in seen["payload"]
    assert seen["payload"]["prices"][0]["amount"] == yearly
    guest = User(telegram_id=9_000_000_000_123, referral_code="stg", first_name="Гость")
    db = SessionLocal()
    db.add(guest)
    db.commit()
    db.refresh(guest)
    guest_token = sign_session(guest.id, "test-secret")
    db.close()
    denied = client.post(
        "/api/payments/stars/invoice",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"plan": "month"},
    )
    assert denied.status_code == 400
    get_settings.cache_clear()


def test_stars_only_without_live_rollypay():
    from app.bot import offer_keyboard, pricing_text

    assert "Stars" in pricing_text()
    assert "СБП" not in pricing_text()
    buttons = [button for row in offer_keyboard().inline_keyboard for button in row]
    assert [button.callback_data for button in buttons] == ["stars:month", "stars:year"]
    assert all("Stars" in button.text for button in buttons)


def test_bot_ruble_checkout_requires_live_provider_and_keeps_stars(monkeypatch, client):
    from app.bot import offer_keyboard, pricing_text
    from app.config import get_settings

    monkeypatch.setenv("WEBAPP_URL", "https://school.example/")
    monkeypatch.setenv("ROLLYPAY_API_KEY", "fake-test-key")
    for sandbox, secret, enabled in [("true", "fake-webhook", False), ("false", "", False),
                                     ("false", "fake-webhook", True)]:
        monkeypatch.setenv("ROLLYPAY_TEST", sandbox)
        monkeypatch.setenv("ROLLYPAY_SIGNING_SECRET", secret)
        get_settings.cache_clear()
        public = client.get("/api/public").json()
        assert public["rollypay_enabled"] is enabled
        assert public["prices"] == {"month": "199.00", "year": "1999.00"}
        assert public["stars"] == {"month": 199, "year": 1999}
        assert client.get("/api/payments/stars/prices").json() == public["stars"]
        rows = [row[0] for row in offer_keyboard().inline_keyboard]
        assert [b.callback_data for b in rows if b.callback_data] == ["stars:month", "stars:year"]
        assert ("СБП" in pricing_text()) is enabled
        if enabled:
            assert rows[0].web_app.url == "https://school.example/premium"
            assert "СБП" in rows[0].text
            assert "Месяц — 199 ₽, год — 1999 ₽" in pricing_text()
        else:
            assert len(rows) == 2
    get_settings.cache_clear()


def test_replayed_charge_after_refund_does_not_restore_access(session):
    from app.stars import apply_stars_refund

    user = _user(session)
    order = _invoice(session, user)
    args = dict(telegram_id=user.telegram_id, charge_id="refund-1", payload=order.order_id,
                total_amount=150, currency="XTR", now=NOW)
    assert apply_stars_success(session, **args) == "ok"
    assert apply_stars_refund(session, charge_id="refund-1", telegram_id=user.telegram_id, now=NOW) == "ok"
    assert apply_stars_success(session, **args) == "duplicate"
    assert not order.premium_applied


def test_stars_refuses_fractional_invoice_amount(session):
    user = _user(session)
    invoice = _invoice(session, user, amount="150.50")
    args = dict(telegram_id=user.telegram_id, payload=invoice.order_id, currency="XTR", total_amount=150)
    assert not validate_stars_pre_checkout(session, **args)[0]
    assert apply_stars_success(session, charge_id="qa", **args) == "rejected"
    assert user.premium_until is None


def _pay_stars(session, user, invoice, charge, when, expiry=None):
    assert apply_stars_success(
        session, telegram_id=user.telegram_id, payload=invoice.order_id, charge_id=charge,
        total_amount=int(invoice.amount), currency="XTR", now=when,
        expiration=int(expiry.replace(tzinfo=timezone.utc).timestamp()) if expiry else None,
        is_recurring=bool(expiry),
    ) == "ok"


def test_month_refund_does_not_shorten_a_prepaid_year(session):
    from app.stars import apply_stars_refund

    user = _user(session)
    annual = _invoice(session, user, plan="year", amount="1500")
    _pay_stars(session, user, annual, "paid-year", NOW)
    month = _invoice(session, user)
    _pay_stars(session, user, month, "overlap", NOW + timedelta(days=1), NOW + timedelta(days=31))
    args = dict(telegram_id=user.telegram_id, charge_id="overlap", now=NOW + timedelta(days=2))
    assert apply_stars_refund(session, **args) == "ok"
    assert apply_stars_refund(session, **args) == "duplicate"
    session.refresh(user)
    assert user.premium_until == NOW + timedelta(days=365)
    assert annual.status == "paid" and month.status == "refunded"
    assert apply_stars_refund(session, **{**args, "charge_id": "paid-year"}) == "ok"
    assert user.premium_until == args["now"]


def test_partial_overlap_only_revokes_new_coverage(session):
    from app.stars import apply_stars_refund

    user = _user(session)
    _pay_stars(session, user, _invoice(session, user, plan="year", amount="1500"), "y", NOW)
    start = NOW + timedelta(days=354)
    _pay_stars(session, user, _invoice(session, user), "m", start, start + timedelta(days=30))
    assert user.premium_until == NOW + timedelta(days=384)
    assert apply_stars_refund(session, charge_id="m", telegram_id=user.telegram_id, now=start) == "ok"
    assert user.premium_until == NOW + timedelta(days=365)


def test_late_refund_preserves_renewal(session):
    from app.stars import apply_stars_refund

    user = _user(session)
    invoice = _invoice(session, user)
    _pay_stars(session, user, invoice, "initial", NOW, NOW + timedelta(days=30))
    _pay_stars(session, user, invoice, "renewal", NOW + timedelta(days=30), NOW + timedelta(days=60))
    when = NOW + timedelta(days=35)
    assert apply_stars_refund(session, charge_id="initial", telegram_id=user.telegram_id, now=when) == "ok"
    assert user.premium_until == NOW + timedelta(days=60)
    assert apply_stars_refund(session, charge_id="renewal", telegram_id=user.telegram_id, now=when) == "ok"
    assert user.premium_until == when
