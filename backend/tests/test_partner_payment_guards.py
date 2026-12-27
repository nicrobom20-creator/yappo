"""Provider evidence must match the order before a partner can earn money."""

import pytest

from app import db, stars
from app.config import get_settings
from app.models import Partner, PartnerAccrual, Payment, PaymentEvent, User
from app.payments import apply_payment_event, event_from_status
from app.security import telegram_webhook_token
from test_learner_webhook import deliver  # offline aiogram transport


def _invoice(session, *, method="rollypay", buyer_id=7611, order="invoice", **fields):
    owner = User(telegram_id=buyer_id + 100, referral_code=f"owner{buyer_id}")
    session.add(owner)
    session.flush()
    partner = Partner(user_id=owner.id, channel="Languages", status="active")
    session.add(partner)
    session.flush()
    user = User(telegram_id=buyer_id, referral_code=f"buyer{buyer_id}", partner_id=partner.id)
    session.add(user)
    session.flush()
    invoice = Payment(user_id=user.id, method=method, plan="month", order_id=order,
                      currency="XTR" if method == "stars" else "RUB", amount="199", **fields)
    session.add(invoice)
    session.commit()
    return user, invoice


RUB = dict(status="paid", event_type="payment.paid", order_id="invoice", payment_id="payment1",
           amount="199.00", payment_currency="RUB", test=False)


def test_rollypay_environment_and_order_references_are_consistent(session):
    user, payment = _invoice(session, payment_id="payment1")
    for fields in ({"environment": "sandbox"}, {"environment": "unknown"}, {"test": 0},
                   {"test": True, "environment": "live"}, {"test": "false"}):
        body = {**RUB, **fields}
        assert event_from_status(body, payment) is None
        assert apply_payment_event(session, body) == "test_mismatch"
    for fields in ({"order_id": "another"}, {"payment_id": "another"}, {"payment_id": "", "order_id": ""}):
        assert event_from_status({**RUB, **fields}, payment) is None
    assert apply_payment_event(session, dict(RUB, amount="198.999")) == "amount_mismatch"
    assert user.premium_until is None and not session.query(PartnerAccrual).count()
    by_id = event_from_status(dict(RUB, order_id="", environment="production"), payment)
    assert apply_payment_event(session, by_id) == "ok"
    session.commit()
    assert session.query(PartnerAccrual).one().order_id == payment.order_id


def test_rollypay_cannot_bind_another_orders_provider_payment(session):
    buyer, payment = _invoice(session)
    _invoice(session, order="other", buyer_id=7612, payment_id="payment1")
    assert apply_payment_event(session, RUB) == "ignored"
    session.commit()
    assert not payment.payment_id and not buyer.premium_until
    assert not session.query(PartnerAccrual).count()
    assert not session.query(PaymentEvent).count()


@pytest.mark.parametrize("fields", [{"is_test": True}, {"status": "error"}, {"status": "canceled"}])
def test_unpayable_stars_invoice_does_not_create_commission(session, fields):
    buyer, payment = _invoice(session, method="stars", **fields)
    args = dict(telegram_id=buyer.telegram_id, payload=payment.order_id, currency="XTR", total_amount=199)
    assert not stars.validate_stars_pre_checkout(session, **args)[0]
    assert stars.apply_stars_success(session, charge_id="test", **args) == "rejected"
    assert not buyer.premium_until and not session.query(PartnerAccrual).count()


def _receipt(charge, **overrides):
    return dict(dict(currency="XTR", total_amount=199, invoice_payload="invoice",
                     telegram_payment_charge_id=charge, provider_payment_charge_id=""), **overrides)


def test_stars_refund_before_success_is_durable_and_specific_to_one_charge(client, deliver):
    with db.SessionLocal() as s:
        _invoice(s, method="stars")
    bot_sender = {"id": 123456, "first_name": "Yappo", "is_bot": True}
    for _ in range(2):
        assert deliver(refunded_payment=_receipt("first"), **{"from": bot_sender}) == []
    assert deliver(successful_payment=_receipt("first")) == []
    with db.SessionLocal() as s:
        assert not s.query(PartnerAccrual).count()
        assert s.query(PaymentEvent).one().event_type == "stars.refund"
        assert not s.query(User).filter_by(telegram_id=7611).one().premium_until
    deliver(successful_payment=_receipt("next", is_recurring=True))
    for _ in range(2):
        deliver(refunded_payment=_receipt("late"), **{"from": bot_sender})
    deliver(successful_payment=_receipt("late", is_recurring=True))
    with db.SessionLocal() as s:
        assert s.query(PartnerAccrual).one().status == "held"
        assert s.query(Payment).one().charge_id == "next"
        assert s.query(User).filter_by(telegram_id=7611).one().premium_until
    deliver(refunded_payment=_receipt("next"), **{"from": bot_sender})
    with db.SessionLocal() as s:
        assert s.query(PartnerAccrual).one().status == "cancelled"
        assert s.query(Payment).one().status == "refunded"


def test_refund_requires_matching_invoice_amount_and_private_chat(client, deliver):
    with db.SessionLocal() as s:
        _invoice(s, method="stars")
    for overrides in ({"invoice_payload": "other"}, {"currency": "RUB"}, {"total_amount": 1}):
        deliver(refunded_payment=_receipt("active", **overrides))
    deliver(refunded_payment=_receipt("active"), group=True)
    deliver(refunded_payment=_receipt("active"), chat={"id": 7111, "type": "private"})
    deliver(successful_payment=_receipt("active"))
    deliver(refunded_payment=_receipt("active"), chat={"id": 7111, "type": "private"})
    with db.SessionLocal() as s:
        assert not s.query(PaymentEvent).count()
        assert s.query(PartnerAccrual).one().status == "held"
        assert s.query(Payment).one().status == "paid"


def test_refund_storage_error_asks_telegram_to_retry(client, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "bot_token", "123456:local-test-only")

    def offline(*args, **kwargs):
        raise RuntimeError("unavailable")

    monkeypatch.setattr(stars, "apply_stars_refund", offline)
    msg = {"chat": {"id": 7611, "type": "private"}, "refunded_payment": _receipt("charge")}
    headers = {"X-Telegram-Bot-Api-Secret-Token": telegram_webhook_token(cfg.app_secret, "bot")}
    assert client.post("/webhooks/telegram", json={"message": msg}, headers=headers).status_code == 503
