from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.models import Partner, PartnerAccrual, PartnerClick, PartnerLink, PartnerPayout, Payment, User
from app.partners import (
    accrue_for_payment,
    balances,
    cancel_accrual,
    economics,
    note_partner_start,
    request_payout,
)
from app.payments import apply_payment_event
from app.services import ServiceError, get_or_create_user


def _partner(session, telegram_id=7001):
    owner, _ = get_or_create_user(session, telegram_id, "daily", "Daily", "")
    partner = Partner(user_id=owner.id, status="active", channel="English Daily", payout_method="rub", payout_requisites="2200123412344412")
    session.add(partner)
    session.flush()
    link = PartnerLink(partner_id=partner.id, code="engdaily", title="Закреп")
    session.add(link)
    session.commit()
    return owner, partner, link


def _buyer(session, telegram_id, start):
    user, created_flag = get_or_create_user(session, telegram_id, "pupil", "Аня", start)
    session.commit()
    return user


def _paid(session, buyer, order_id="yp_order_1", amount="199.00", plan="month", method="rollypay", test=False):
    payment = Payment(
        user_id=buyer.id,
        order_id=order_id,
        plan=plan,
        amount=amount,
        currency="RUB" if method != "stars" else "XTR",
        status="paid",
        method=method,
        days=30 if plan != "year" else 365,
        is_test=test,
        premium_applied=True,
    )
    session.add(payment)
    session.commit()
    return payment


def test_first_touch_partner_link_does_not_move_and_ignores_a_later_ref(session):
    _partner(session)
    first = _buyer(session, 7101, "p_engdaily")
    assert first.partner_id is not None
    assert first.referred_by_id is None
    again, _ = get_or_create_user(session, 7101, "pupil", "Аня", "p_other")
    session.commit()
    assert again.partner_id == first.partner_id
    clicks = session.scalar(select(func.count()).select_from(PartnerClick))
    assert clicks == 1
    friend, _ = get_or_create_user(session, 7102, "friend", "Друг", "")
    friend.referral_code = "abcdref1"
    session.commit()
    via_friend = _buyer(session, 7103, "ref_abcdref1")
    assert via_friend.partner_id is None
    assert via_friend.referred_by_id == friend.id
    later, _ = get_or_create_user(session, 7103, "friend", "Друг", "p_engdaily")
    session.commit()
    assert later.partner_id is None


def test_existing_user_is_not_attributed(session):
    _partner(session)
    old, _ = get_or_create_user(session, 7110, "old", "Стас", "")
    session.commit()
    note_partner_start(session, old, False, "p_engdaily")
    session.commit()
    assert old.partner_id is None
    assert session.scalar(select(func.count()).select_from(PartnerClick)) == 1


def test_rollypay_uses_payment_fee_and_stars_use_ruble_tariff(session):
    from app.config import get_settings

    settings = get_settings()
    card = Payment(user_id=1, order_id="c", plan="month", amount="199.00", currency="RUB", status="paid", method="rollypay", days=30)
    gross, fee, net, share = economics(card, {"fee": "10.00"}, settings)
    assert gross == Decimal("199.00")
    assert fee == Decimal("10.00")
    assert net == Decimal("189.00")
    assert share == Decimal("94.50")
    fallback = economics(card, {}, settings)
    assert fallback[1] == Decimal("19.90")
    assert fallback[3] == Decimal("89.55")
    stars = Payment(user_id=1, order_id="s", plan="year", amount="1500", currency="XTR", status="paid", method="stars", days=365)
    gross, fee, net, share = economics(stars, {}, settings)
    assert gross == Decimal("1999.00")
    assert fee == Decimal("199.90")
    assert share == Decimal("899.55")


def test_accrual_is_idempotent_skips_tests_and_self_purchases(session):
    owner, partner, link = _partner(session)
    buyer = _buyer(session, 7120, "p_engdaily")
    payment = _paid(session, buyer)
    assert accrue_for_payment(session, payment, buyer, event={"fee": "19.90"}) == "ok"
    assert accrue_for_payment(session, payment, buyer) == "duplicate"
    session.commit()
    assert session.scalar(select(func.count()).select_from(PartnerAccrual)) == 1
    test_payment = _paid(session, buyer, order_id="yp_test", test=True)
    assert accrue_for_payment(session, test_payment, buyer) == "skip"
    owner.partner_id = partner.id
    owner.partner_link_id = link.id
    session.commit()
    own = _paid(session, owner, order_id="yp_self")
    assert accrue_for_payment(session, own, owner) == "skip"


def test_gift_is_credited_to_the_buyer_partner(session):
    _partner(session)
    buyer = _buyer(session, 7130, "p_engdaily")
    friend, _ = get_or_create_user(session, 7131, "gifted", "Петя", "")
    session.commit()
    payment = Payment(
        user_id=buyer.id,
        order_id="yp_gift_p",
        plan="gift",
        amount="199.00",
        currency="RUB",
        status="pending",
        method="rollypay",
        days=30,
        gift_code="giftcode1",
        is_test=False,
    )
    session.add(payment)
    session.commit()
    result = apply_payment_event(session, {
        "event_type": "payment.paid",
        "order_id": "yp_gift_p",
        "amount": "199.00",
        "currency": "RUB",
        "test": False,
        "payment_id": "pay1",
        "fee": "19.90",
    })
    session.commit()
    assert result == "ok"
    row = session.scalar(select(PartnerAccrual).where(PartnerAccrual.order_id == "yp_gift_p"))
    assert row is not None
    assert row.user_id == buyer.id
    assert row.share == "89.55"
    assert friend.partner_id is None


def test_hold_then_refund_cancels_and_a_late_refund_reduces_the_next_payout(session):
    _partner(session)
    buyer = _buyer(session, 7140, "p_engdaily")
    payment = _paid(session, buyer, order_id="yp_hold")
    accrue_for_payment(session, payment, buyer, event={"fee": "0.00"}, now=datetime(2026, 12, 1, 12, 0))
    session.commit()
    now = datetime(2026, 12, 1, 12, 0)
    box = balances(session, buyer.partner_id, now)
    assert box["available"] == "0.00"
    assert box["held"] == "99.50"
    assert cancel_accrual(session, "yp_hold") == "cancelled"
    session.commit()
    assert balances(session, buyer.partner_id, now)["held"] == "0.00"

    second = _paid(session, buyer, order_id="yp_paid_out", amount="1999.00", plan="year")
    accrue_for_payment(session, second, buyer, event={"fee": "0.00"}, now=datetime(2026, 1, 1))
    session.commit()
    accrual = session.scalar(select(PartnerAccrual).where(PartnerAccrual.order_id == "yp_paid_out"))
    accrual.hold_until = datetime(2026, 1, 2)
    session.add(PartnerPayout(
        partner_id=buyer.partner_id,
        amount=accrual.share,
        method="rub",
        requisites="2200",
        status="paid",
        paid_at=datetime(2026, 2, 1),
    ))
    session.commit()
    cancel_accrual(session, "yp_paid_out")
    session.commit()
    owed = balances(session, buyer.partner_id, datetime(2026, 4, 1))
    assert owed["available"] == "0.00"
    assert Decimal(owed["debt"]) == Decimal(accrual.share)
    third = _paid(session, buyer, order_id="yp_next", amount="1999.00", plan="year")
    accrue_for_payment(session, third, buyer, event={"fee": "0.00"}, now=datetime(2026, 3, 1))
    session.commit()
    fresh = session.scalar(select(PartnerAccrual).where(PartnerAccrual.order_id == "yp_next"))
    fresh.hold_until = datetime(2026, 3, 2)
    session.commit()
    later = balances(session, buyer.partner_id, datetime(2026, 4, 1))
    assert later["debt"] == "0.00"
    assert later["available"] == "0.00"


def test_payout_needs_one_thousand_rubles(session):
    owner, partner, _link = _partner(session)
    buyer = _buyer(session, 7150, "p_engdaily")
    payment = _paid(session, buyer, order_id="yp_small")
    accrue_for_payment(session, payment, buyer, event={"fee": "0"}, now=datetime(2026, 1, 1))
    session.commit()
    row = session.scalar(select(PartnerAccrual))
    row.hold_until = datetime(2026, 1, 2)
    session.commit()
    try:
        request_payout(session, owner, now=datetime(2026, 2, 1))
        raise AssertionError("small balance")
    except ServiceError as error:
        assert error.status == 400
    for index in range(12):
        extra = _paid(session, buyer, order_id=f"yp_bulk_{index}", amount="199.00")
        accrue_for_payment(session, extra, buyer, event={"fee": "0"}, now=datetime(2026, 1, 1))
    session.commit()
    for item in session.scalars(select(PartnerAccrual)).all():
        item.hold_until = datetime(2026, 1, 2)
    session.commit()
    payout = request_payout(session, owner, now=datetime(2026, 2, 1))
    assert Decimal(payout.amount) >= Decimal("1000.00")
    assert payout.status == "requested"


def test_concurrent_confirmation_and_payout_reservation(session, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from app import db

    monkeypatch.setattr("app.partners.notify_owner", lambda *_: None)
    owner, partner, _ = _partner(session)
    buyer = _buyer(session, 7250, "p_engdaily")
    owner_id = owner.id
    date = datetime(2026, 1, 1)
    for i in range(2):
        session.add(Payment(user_id=buyer.id, order_id=f"order-{i}", amount="1999.00",
                            plan="year", days=365, is_test=False))
    session.commit()

    def confirm(i):
        with db.SessionLocal() as conn:
            gate.wait(timeout=5)
            status = apply_payment_event(conn, dict(order_id=f"order-{i}", payment_id=f"pay-{i}",
                event_type="payment.paid", amount="1999.00", fee="0.00", test=False), now=date)
            conn.commit()
            return status

    def request(_):
        with db.SessionLocal() as conn:
            u = conn.get(User, owner_id)
            gate.wait(timeout=5)
            try:
                request_payout(conn, u, "1000.00", now=date + timedelta(days=30))
                return "reserved"
            except ServiceError as exc:
                assert exc.status == 400
                return "rejected"

    gate = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(2):
            assert sorted(pool.map(confirm, [i, i])) == ["duplicate", "ok"]
        assert sorted(pool.map(request, range(2))) == ["rejected", "reserved"]
    session.expire_all()
    assert buyer.premium_until == date + timedelta(days=730)
    assert session.scalar(select(func.count(PartnerAccrual.id))) == 2
    assert session.scalar(select(func.count(PartnerPayout.id))) == 1
    assert balances(session, partner.id, date + timedelta(days=30))["available"] == "999.00"
