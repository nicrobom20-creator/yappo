import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta

import pytest

from app.models import Payment, User
from app.payments import apply_payment_event
from app.security import secure_compare, signature_is_fresh, verify_rollypay_signature

NOW = datetime(2026, 3, 1, 12, 0, 0)
SECRET = "sign-secret"


def test_signature_is_hmac_of_timestamp_dot_raw_body():
    raw = b'{"event_type":"payment.paid","amount":"199.00"}'
    timestamp = "1710000000"
    good = hmac.new(SECRET.encode(), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    assert verify_rollypay_signature(raw, timestamp, good, SECRET)
    assert verify_rollypay_signature(raw, timestamp, good.upper(), SECRET)
    assert not verify_rollypay_signature(raw + b" ", timestamp, good, SECRET)
    assert not verify_rollypay_signature(raw, "1710000001", good, SECRET)
    assert not verify_rollypay_signature(raw, timestamp, "ab", SECRET)
    assert not verify_rollypay_signature(raw, timestamp, good, "other-secret")
    assert not verify_rollypay_signature(raw, "", good, SECRET)
    assert not verify_rollypay_signature(raw, timestamp, "", SECRET)
    assert secure_compare("abc", "abcd") is False


def _patch_status(monkeypatch, body: dict):
    from app.config import get_settings

    monkeypatch.setenv("ROLLYPAY_API_KEY", "test-key")
    get_settings.cache_clear()

    async def fake_fetch(payment_id, settings):
        assert payment_id == body["payment_id"]
        assert settings.rollypay_api_key == "test-key"
        return body

    monkeypatch.setattr("app.payments.fetch_rollypay_payment", fake_fetch)
    return get_settings


def test_status_body_becomes_the_same_paid_event(session, monkeypatch):
    import asyncio

    from app.payments import event_from_status, reconcile_payment

    get_settings = _patch_status(
        monkeypatch,
        {"payment_id": "pay_77", "order_id": "yp-77", "status": "paid", "amount": "199.00", "payment_currency": "RUB", "test": True},
    )
    user = _user(session, 77)
    payment = _payment(session, user, order_id="yp-77", amount="199.00")
    payment.payment_id = "pay_77"
    session.commit()
    event = event_from_status(
        {"payment_id": "pay_77", "order_id": "yp-77", "status": "paid", "amount": "199.00", "payment_currency": "RUB"},
        payment,
    )
    assert event["event_type"] == "payment.paid"
    assert event["currency"] == "RUB"
    assert event["test"] is True

    state = asyncio.run(reconcile_payment(session, payment, get_settings()))
    assert state == "paid"
    session.refresh(user)
    assert user.premium_until is not None
    again = asyncio.run(reconcile_payment(session, payment, get_settings()))
    assert again == "paid"


def test_ambiguous_status_follows_server_mode_and_exact_fields(session, monkeypatch, caplog):
    import logging

    from app.config import get_settings
    from app.payments import event_from_status

    user = _user(session, 81)
    live = _payment(session, user, order_id="yp-live", amount="199.00", is_test=False)
    caplog.set_level(logging.WARNING, logger="yappo.payments")
    monkeypatch.setenv("ROLLYPAY_TEST", "false")
    get_settings.cache_clear()
    body = {"status": "paid", "amount": "199.00", "payment_currency": "RUB", "order_id": "yp-live"}
    event = event_from_status(body, live)
    assert event is not None
    assert event["test"] is False
    assert "omitted test and environment" in caplog.text
    assert event_from_status({**body, "order_id": ""}, live) is None
    assert event_from_status({**body, "amount": "1.00"}, live) is None

    monkeypatch.setenv("ROLLYPAY_TEST", "true")
    get_settings.cache_clear()
    assert event_from_status(body, live) is None

    marked = event_from_status({**body, "environment": "production"}, live)
    assert marked is not None
    assert marked["test"] is False
    monkeypatch.setenv("ROLLYPAY_TEST", "true")
    get_settings.cache_clear()


def test_status_amount_mismatch_does_not_grant(session, monkeypatch):
    import asyncio

    from app.payments import reconcile_payment

    get_settings = _patch_status(
        monkeypatch,
        {"payment_id": "pay_78", "order_id": "yp-78", "status": "paid", "amount": "1.00", "payment_currency": "RUB", "test": True},
    )
    user = _user(session, 78)
    payment = _payment(session, user, order_id="yp-78", amount="199.00")
    payment.payment_id = "pay_78"
    session.commit()
    state = asyncio.run(reconcile_payment(session, payment, get_settings()))
    assert state == "pending"
    session.refresh(user)
    assert user.premium_until is None


def test_processing_and_incomplete_status_do_not_grant(session, monkeypatch):
    import asyncio

    from app.payments import reconcile_payment

    get_settings = _patch_status(
        monkeypatch,
        {"payment_id": "pay_79", "order_id": "yp-79", "status": "processing", "amount": "199.00", "payment_currency": "RUB", "test": True},
    )
    user = _user(session, 79)
    payment = _payment(session, user, order_id="yp-79", amount="199.00")
    payment.payment_id = "pay_79"
    session.commit()
    state = asyncio.run(reconcile_payment(session, payment, get_settings()))
    assert state == "pending"
    session.refresh(user)
    assert user.premium_until is None

    async def incomplete(payment_id, settings):
        return {"payment_id": "pay_79", "order_id": "yp-79", "status": "paid", "test": True}

    monkeypatch.setattr("app.payments.fetch_rollypay_payment", incomplete)
    state = asyncio.run(reconcile_payment(session, payment, get_settings()))
    assert state == "pending"
    session.refresh(user)
    assert user.premium_until is None


def test_sync_endpoint_activates_premium_once(client, monkeypatch):
    from app.config import get_settings
    from app.db import SessionLocal
    from app.models import Payment

    created = client.post(
        "/api/auth/register",
        json={"email": "pay@example.com", "password": "secretpass", "name": "Аня"},
    )
    assert created.status_code == 200, created.text
    token = created.json()["token"]
    user_id = created.json()["user"]["id"]
    db = SessionLocal()
    db.add(Payment(
        user_id=user_id,
        order_id="yp-sync",
        plan="month",
        amount="199.00",
        currency="RUB",
        status="pending",
        payment_id="pay_sync",
        is_test=True,
        days=30,
    ))
    db.commit()
    db.close()
    _patch_status(
        monkeypatch,
        {"payment_id": "pay_sync", "order_id": "yp-sync", "status": "paid", "amount": "199.00", "payment_currency": "RUB", "test": True},
    )
    headers = {"Authorization": f"Bearer {token}"}
    first = client.post("/api/billing/sync", headers=headers, json={"order_id": "yp-sync"})
    assert first.status_code == 200, first.text
    assert first.json()["state"] == "paid"
    assert first.json()["user"]["premium"] is True
    until = first.json()["user"]["premium_until"]
    second = client.post("/api/billing/sync", headers=headers, json={"order_id": "yp-sync"})
    assert second.status_code == 200
    assert second.json()["state"] == "paid"
    assert second.json()["user"]["premium_until"] == until
    get_settings.cache_clear()


def test_timestamp_window():
    assert signature_is_fresh(str(int(time.time())), max_age=300)
    assert not signature_is_fresh(str(int(time.time()) - 1000), max_age=300)
    assert not signature_is_fresh("nope", max_age=300)


def _user(session, telegram_id=10, **extra):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"code{telegram_id}",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        timezone="Europe/Moscow",
        daily_goal=15,
        **extra,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _payment(session, user, order_id="order-1", amount="199.00", days=30, is_test=True):
    payment = Payment(
        user_id=user.id,
        order_id=order_id,
        plan="month",
        amount=amount,
        currency="RUB",
        status="pending",
        is_test=is_test,
        days=days,
    )
    session.add(payment)
    session.commit()
    return payment


def _event(order_id="order-1", amount="199.00", test=True, payment_id="pay_1", event_type="payment.paid"):
    return {
        "event_type": event_type,
        "payment_id": payment_id,
        "order_id": order_id,
        "status": event_type.split(".")[-1],
        "amount": amount,
        "currency": "RUB",
        "test": test,
    }


def _partner_order(session):
    from app.models import Partner, PartnerLink

    owner = _user(session, 810)
    partner = Partner(user_id=owner.id, status="active", channel="Lessons",
                      payout_method="sbp", payout_requisites="70000001122")
    session.add(partner)
    session.flush()
    link = PartnerLink(partner_id=partner.id, code="lessons", title="Lessons")
    session.add(link)
    session.flush()
    buyer = _user(session, 811, partner_id=partner.id, partner_link_id=link.id)
    payment = _payment(session, buyer, is_test=False)
    payment.payment_id = "pay_1"
    session.commit()
    return partner, buyer, payment


@pytest.mark.parametrize("key", ["fee", "commission", "fee_amount"])
def test_status_first_keeps_actual_partner_fee_and_deduplicates_webhook(session, monkeypatch, key):
    import asyncio

    from app.models import PartnerAccrual
    from app.payments import reconcile_payment

    partner, buyer, payment = _partner_order(session)
    paid = {**_event(test=False), key: "10.00"}
    get_settings = _patch_status(monkeypatch, paid)
    assert asyncio.run(reconcile_payment(session, payment, get_settings())) == "paid"
    assert apply_payment_event(session, paid) == "duplicate"
    session.commit()
    row = session.query(PartnerAccrual).one()
    assert (row.partner_id, row.link_id, row.user_id) == (partner.id, buyer.partner_link_id, buyer.id)
    assert (row.gross, row.fee, row.net, row.share) == ("199.00", "10.00", "189.00", "94.50")
    refund = _event(test=False, event_type="payment.refunded")
    assert apply_payment_event(session, refund) == "ok"
    session.commit()
    assert apply_payment_event(session, refund) == "duplicate"
    assert session.query(PartnerAccrual).one().status == "cancelled"


def test_status_first_checks_self_purchase_and_keeps_payment_details_private(session, monkeypatch, caplog):
    import asyncio
    import logging

    from app.models import AuditEntry, PartnerAccrual, PaymentEvent
    from app.payments import event_from_status, reconcile_payment

    partner, buyer, payment = _partner_order(session)
    caplog.set_level(logging.INFO, logger="yappo.payments")
    phone = "+7 000 000-11-22"
    paid = dict(_event(test=False), phone=phone, account="00000000003344",
                email="payer@example.test", unrelated={"private": True})
    get_settings = _patch_status(monkeypatch, paid)
    status = event_from_status(paid, payment)
    assert "email" not in status and "unrelated" not in status
    assert asyncio.run(reconcile_payment(session, payment, get_settings())) == "paid"
    assert apply_payment_event(session, paid) == "duplicate"
    assert buyer.premium_until and partner.payouts_frozen
    assert not session.query(PartnerAccrual).count()
    recorded = [vars(row) for model in (PaymentEvent, AuditEntry, Payment) for row in session.query(model)]
    for private in (phone, partner.payout_requisites, paid["email"], paid["account"]):
        assert private not in caplog.text and private not in str(recorded)


@pytest.mark.parametrize(("fields", "fee", "share"), [
    ({"fee": 0}, "0.00", "99.50"),
    ({"fee": "199.00"}, "199.00", "0.00"),
    ({"fee": "-0.001"}, "19.90", "89.55"),
    ({"fee": "-50.00"}, "19.90", "89.55"),
    ({"fee": "199.01"}, "19.90", "89.55"),
    ({"fee": "NaN", "commission": "bad", "fee_amount": 10}, "10.00", "94.50"),
    ({"fee": True, "commission": "Infinity"}, "19.90", "89.55"),
])
def test_rollypay_fee_falls_back_only_for_invalid_fields(fields, fee, share):
    from app.partners import economics

    payment = Payment(amount="199.00", method="rollypay", currency="RUB")
    _, actual_fee, _, actual_share = economics(payment, fields)
    assert (str(actual_fee), str(actual_share)) == (fee, share)


def test_paid_event_activates_and_extends_premium(session):
    user = _user(session)
    _payment(session, user)
    assert apply_payment_event(session, _event(), now=NOW) == "ok"
    session.commit()
    session.refresh(user)
    assert user.premium_until == NOW + timedelta(days=30)

    user.premium_until = NOW + timedelta(days=10)
    session.commit()
    _payment(session, user, order_id="order-2")
    assert apply_payment_event(session, _event(order_id="order-2", payment_id="pay_2"), now=NOW) == "ok"
    session.commit()
    session.refresh(user)
    assert user.premium_until == NOW + timedelta(days=40)


def test_duplicate_paid_event_does_not_extend_again(session):
    user = _user(session)
    _payment(session, user)
    assert apply_payment_event(session, _event(), now=NOW) == "ok"
    session.commit()
    assert apply_payment_event(session, _event(), now=NOW) == "duplicate"
    session.commit()
    session.refresh(user)
    assert user.premium_until == NOW + timedelta(days=30)


def test_amount_currency_and_test_mismatches_do_not_activate(session):
    user = _user(session)
    _payment(session, user)
    assert apply_payment_event(session, _event(amount="199.01"), now=NOW) == "amount_mismatch"
    assert apply_payment_event(session, {**_event(), "currency": "USD"}, now=NOW) == "currency_mismatch"
    assert apply_payment_event(session, _event(test=False), now=NOW) == "test_mismatch"
    session.commit()
    session.refresh(user)
    assert user.premium_until is None


def test_canceled_does_not_grant_premium(session):
    user = _user(session)
    payment = _payment(session, user)
    status = apply_payment_event(session, _event(event_type="payment.canceled"), now=NOW)
    session.commit()
    session.refresh(user)
    session.refresh(payment)
    assert status == "ok"
    assert user.premium_until is None
    assert payment.status == "canceled"


def _signed(payload: dict, secret=SECRET, timestamp=None):
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()
    timestamp = timestamp or str(int(time.time()))
    signature = hmac.new(secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return raw, timestamp, signature


def test_webhook_rejects_bad_signature_and_activates_on_valid_one(client):
    from app.db import SessionLocal

    db = SessionLocal()
    user = _user(db, telegram_id=77)
    _payment(db, user, order_id="order-http")
    payload = _event(order_id="order-http", payment_id="pay_http")
    raw, timestamp, signature = _signed(payload)

    bad = client.post(
        "/webhooks/rollypay",
        content=raw,
        headers={"X-Timestamp": timestamp, "X-Signature": "deadbeef", "Content-Type": "application/json"},
    )
    assert bad.status_code == 403
    db.refresh(user)
    assert user.premium_until is None

    tampered = raw.replace(b"199.00", b"199.01")
    forged = hmac.new(SECRET.encode(), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    forged_response = client.post(
        "/webhooks/rollypay",
        content=tampered,
        headers={"X-Timestamp": timestamp, "X-Signature": forged, "Content-Type": "application/json"},
    )
    assert forged_response.status_code == 403

    ok = client.post(
        "/webhooks/rollypay",
        content=raw,
        headers={"X-Timestamp": timestamp, "X-Signature": signature, "Content-Type": "application/json"},
    )
    assert ok.status_code == 200
    db.refresh(user)
    assert user.premium_until is not None
    again = client.post(
        "/webhooks/rollypay",
        content=raw,
        headers={"X-Timestamp": timestamp, "X-Signature": signature, "Content-Type": "application/json"},
    )
    assert again.status_code == 200
    assert again.json()["status"] == "duplicate"
    db.close()


def test_refund_before_paid_is_terminal(session):
    user = _user(session)
    payment = _payment(session, user)
    assert apply_payment_event(session, _event(event_type="payment.refunded"), now=NOW) == "ok"
    session.commit()
    assert apply_payment_event(session, _event(), now=NOW) == "ignored"
    session.commit()
    assert payment.status == "refunded"
    assert user.premium_until is None


def test_wrong_payment_reference_or_mode_cannot_activate(session):
    user = _user(session)
    payment = _payment(session, user)
    payment.payment_id = "pay_1"
    session.commit()
    assert apply_payment_event(session, _event(payment_id="other"), now=NOW) == "ignored"
    assert apply_payment_event(session, _event(test="false"), now=NOW) == "test_mismatch"
    assert not payment.premium_applied


def test_rollypay_chargeback_preserves_active_stars_month(session):
    user = _user(session)
    _payment(session, user)
    assert apply_payment_event(session, _event(), now=NOW) == "ok"
    session.commit()
    expiry = NOW + timedelta(days=32)
    session.add(Payment(
        user_id=user.id, order_id="paid_stars", method="stars", plan="month", amount="150",
        currency="XTR", status="paid", premium_applied=True, paid_at=NOW + timedelta(days=2),
        subscription_until=expiry, days=30,
    ))
    user.premium_until = expiry
    session.commit()
    assert apply_payment_event(session, _event(event_type="payment.chargeback"), now=NOW + timedelta(days=3)) == "ok"
    session.commit()
    session.refresh(user)
    assert user.premium_until == expiry


def test_refund_ignores_other_buyers_and_unclaimed_gifts(session):
    user, other = _user(session, 100), _user(session, 101)
    _payment(session, user)
    assert apply_payment_event(session, _event(), now=NOW) == "ok"
    session.commit()
    for buyer, plan in [(user, "gift"), (other, "month")]:
        session.add(Payment(
            user_id=buyer.id, order_id="other_" + plan, plan=plan, amount="199", days=30,
            status="paid", premium_applied=True, paid_at=NOW,
        ))
    session.commit()
    when = NOW + timedelta(days=1)
    assert apply_payment_event(session, _event(event_type="payment.refunded"), now=when) == "ok"
    session.commit()
    assert user.premium_until == when


@pytest.mark.parametrize("after_hold", [False, True])
def test_one_confirmed_fee_for_an_estimated_sale_without_changing_settled_balances(session, monkeypatch, after_hold):
    from app.config import get_settings
    from app.models import AuditEntry, PartnerAccrual
    from app.payments import event_from_status

    partner, buyer, payment = _partner_order(session)
    event = _event(test=False)
    assert apply_payment_event(session, event_from_status(event, payment), now=NOW) == "ok"
    session.commit()
    row = session.query(PartnerAccrual).one()
    expiry = buyer.premium_until
    assert row.share == "89.55" and row.pending_fee_share_rate == "0.50"
    monkeypatch.setattr(get_settings(), "partner_share", "0.25")
    stamp = row.hold_until if after_hold else row.hold_until - timedelta(seconds=1)
    assert apply_payment_event(session, dict(event, fee="bad"), now=stamp) == "duplicate"
    assert apply_payment_event(session, dict(event, amount="1.00", fee="0.00"), now=stamp) == "amount_mismatch"
    assert apply_payment_event(session, dict(event, payment_id="different", fee="2.00"), now=stamp) == "ignored"
    for fee in ("10.00", "10.00", "13.00"):
        assert apply_payment_event(session, dict(event, fee=fee), now=stamp) == "duplicate"
        session.commit()
    session.refresh(row)
    assert not row.pending_fee_share_rate
    expected = ("19.90", "179.10", "89.55") if after_hold else ("10.00", "189.00", "94.50")
    assert (row.fee, row.net, row.share) == expected
    assert session.query(PartnerAccrual).count() == 1
    assert buyer.premium_until == expiry
    audit = session.query(AuditEntry).one()
    assert audit.action == ("commission.review" if after_hold else "commission.fee")
    assert audit.target == row.id and "89.55" in audit.detail and "94.50" in audit.detail


def test_late_fee_never_revives_a_refunded_order(session):
    from app.models import AuditEntry, PartnerAccrual

    _partner_order(session)
    event = _event(test=False)
    assert apply_payment_event(session, event, now=NOW) == "ok"
    session.commit()
    assert apply_payment_event(session, dict(event, event_type="payment.refunded"), now=NOW) == "ok"
    session.commit()
    assert apply_payment_event(session, dict(event, fee="10"), now=NOW) == "duplicate"
    session.commit()
    row = session.query(PartnerAccrual).one()
    assert row.status == "cancelled" and row.share == "89.55"
    assert session.query(AuditEntry).one().action == "commission.cancel"
