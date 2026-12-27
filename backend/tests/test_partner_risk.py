"""Financial controls are tested only with local, synthetic payment events."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app import partners
from app.config import get_settings
from app.models import AuditEntry, Partner, PartnerAccrual, PartnerLink, PartnerPayerSignal, Payment
from app.payments import apply_payment_event
from app.services import ServiceError, get_or_create_user

NOW = datetime(2026, 1, 1)
OWNER = 45123
PHONE = "+70000001234"


@pytest.fixture
def channel(session, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "owner_telegram_id", OWNER)
    monkeypatch.setattr(partners, "notify_partner_event", lambda *a, **k: None)
    monkeypatch.setattr(partners, "notify_owner", lambda *a, **k: None)
    creator = get_or_create_user(session, 10010)[0]
    partner = Partner(user_id=creator.id, status="active", channel="Local")
    session.add(partner)
    session.flush()
    session.add(PartnerLink(partner_id=partner.id, code="signup", title="Example"))
    session.commit()
    return creator, partner


def _sale(s, uid, order, *, start="p_signup", when=NOW, **fields):
    buyer = get_or_create_user(s, uid, start_param=start)[0]
    s.add(Payment(user_id=buyer.id, order_id=order, amount="1999.00", plan="year", method="rollypay"))
    s.commit()
    event = dict(order_id=order, payment_id="pay-" + order, test=False, currency="RUB",
                 event_type="payment.paid", amount="1999.00", fee="19.90", **fields)
    assert apply_payment_event(s, event, now=when) == "ok"
    s.commit()
    return event


def test_late_destination_is_flagged_even_if_entered_after_the_payment(session, channel):
    creator, account = channel
    _sale(session, 10011, "first", phone=PHONE)
    _sale(session, 10011, "renewal", phone=PHONE)
    assert not account.payouts_frozen
    partners.save_requisites(session, creator, "sbp", "8 (000) 000-12-34")
    assert account.payouts_frozen
    with pytest.raises(ServiceError) as err:
        partners.request_payout(session, creator, now=NOW + timedelta(days=30))
    assert err.value.status == 403
    original = partners.balances(session, account.id, NOW + timedelta(days=30))
    partners.save_requisites(session, creator, "sbp", "+70000005678")
    assert account.payouts_frozen
    partners.resume_payouts(session, account.id, actor=OWNER, review_id=account.payout_review_id)
    partners.save_requisites(session, creator, "sbp", PHONE)
    assert not account.payouts_frozen
    assert partners.balances(session, account.id, NOW + timedelta(days=30)) == original
    assert all(PHONE not in a.detail for a in session.scalars(select(AuditEntry)))


def test_late_payer_details_prompt_one_review_without_discarding_an_earning(session, channel):
    creator, account = channel
    partners.save_requisites(session, creator, "sbp", PHONE)
    event = _sale(session, 10011, "first")
    assert not account.payouts_frozen
    event.update(phone=PHONE)
    for _ in range(2):
        assert apply_payment_event(session, event, now=NOW) == "duplicate"
        session.commit()
    assert account.payouts_frozen and session.query(PartnerPayerSignal).count() == 1
    assert session.query(PartnerAccrual).one().share == "989.55"
    partners.resume_payouts(session, account.id, actor=OWNER, review_id=account.payout_review_id)
    assert apply_payment_event(session, event, now=NOW) == "duplicate"
    session.commit()
    assert not account.payouts_frozen


def test_distinct_payers_and_repeat_orders_are_not_the_same_as_a_shared_source(session, channel):
    creator, account = channel
    for i in range(4):
        _sale(session, 10011, f"renew{i}", phone=PHONE)
    _sale(session, 10012, "second", phone=PHONE)
    _sale(session, 10013, "other", phone="+70000001235")
    _sale(session, 10014, "masked", phone="+7 (•••) •••-12-34", card="****1234")
    assert not account.payouts_frozen
    assert session.query(PartnerPayerSignal).count() == 6
    _sale(session, 10015, "third", phone=PHONE)
    assert account.payouts_frozen
    assert session.query(PartnerAccrual).count() == 8
    assert partners.partner_view(session, creator)["links"][0]["purchases"] == 8
    assert PHONE not in str(partners.admin_snapshot(session))


def test_payer_tag_is_partner_specific_and_ignores_expired_or_refunded_sales(session, channel):
    creator, account = channel
    _sale(session, 10011, "old", phone=PHONE, when=NOW - timedelta(days=60))
    second = _sale(session, 10012, "returned", phone=PHONE)
    assert apply_payment_event(session, dict(second, event_type="payment.refunded"), now=NOW) == "ok"
    session.commit()
    _sale(session, 10013, "current", phone=PHONE)
    _sale(session, 10014, "current2", phone=PHONE)
    other = get_or_create_user(session, 20011)[0]
    account2 = Partner(user_id=other.id, status="active")
    session.add(account2)
    session.flush()
    session.add(PartnerLink(partner_id=account2.id, code="other", title="Test"))
    session.commit()
    _sale(session, 20012, "separate", start="p_other", phone=PHONE)
    assert not account.payouts_frozen and not account2.payouts_frozen
    tags = set(session.scalars(select(PartnerPayerSignal.tag)))
    assert len(tags) == 2 and all(len(tag) == 64 and PHONE not in tag for tag in tags)
    for view in (partners.partner_view(session, creator), partners.admin_snapshot(session)):
        assert all(tag not in str(view) for tag in tags)
