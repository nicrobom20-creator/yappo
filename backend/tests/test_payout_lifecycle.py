from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

import pytest
from sqlalchemy import select

from app import db, partners
from app.config import get_settings
from app.models import AuditEntry, Partner, PartnerAccrual, PartnerPayout, User
from app.services import ServiceError


OWNER = 99110
DESTINATION = "+70000001234"


@pytest.fixture
def account(session, monkeypatch):
    monkeypatch.setattr(get_settings(), "owner_telegram_id", OWNER)
    monkeypatch.setattr(partners, "notify_owner", lambda *_: None)
    monkeypatch.setattr(partners, "notify_partner_event", lambda *a, **k: None)
    user = User(telegram_id=551, referral_code="channel")
    buyer = User(telegram_id=552, referral_code="reader")
    session.add_all((user, buyer))
    session.flush()
    partner = Partner(user_id=user.id, status="active", payout_method="sbp", payout_requisites=DESTINATION)
    session.add(partner)
    session.flush()
    session.add(PartnerAccrual(partner_id=partner.id, user_id=buyer.id, order_id="sale",
                               share="2500.00", hold_until=datetime(2020, 1, 1)))
    session.commit()
    return user, partner


def test_destination_requires_owner_and_approval_and_never_appears_in_audit(session, account):
    user, partner = account
    row = partners.request_payout(session, user)
    with pytest.raises(ServiceError) as err:
        partners.set_payout_status(session, row.id, "paid", actor=OWNER)
    assert err.value.status == 409
    with pytest.raises(ServiceError):
        partners.payout_destination(session, row.id, actor=OWNER)
    for _ in range(2):
        partners.set_payout_status(session, row.id, "approved", actor=OWNER)
    with pytest.raises(ServiceError) as err:
        partners.payout_destination(session, row.id, actor=OWNER + 1)
    assert err.value.status == 403
    with pytest.raises(ServiceError):
        partners.save_requisites(session, user, "sbp", "+70000005678")
    # Even a legacy record with a different default must use this request's snapshot.
    partner.payout_requisites = "+70000009999"
    session.commit()
    assert partners.payout_destination(session, row.id, actor=OWNER) == {
        "id": row.id, "method": "sbp", "amount": "2500.00", "requisites": DESTINATION,
    }
    assert DESTINATION not in str(partners.admin_snapshot(session))
    assert DESTINATION not in str(partners.payout_history(session, user))
    partners.set_payout_status(session, row.id, "paid", actor=OWNER)
    with pytest.raises(ServiceError):
        partners.payout_destination(session, row.id, actor=OWNER)
    with pytest.raises(ServiceError):
        partners.set_payout_status(session, row.id, "paid", actor=OWNER)
    logs = session.scalars(select(AuditEntry).order_by(AuditEntry.id)).all()
    assert [entry.action for entry in logs] == [
        "payout.request", "payout.approved", "payout.destination", "payout.paid",
    ]
    assert logs[2].actor == OWNER and logs[2].target == row.id
    assert all(DESTINATION not in entry.detail for entry in logs)
    assert partners.balances(session, partner.id)["paid"] == "2500.00"


@pytest.mark.parametrize("reason", ["refund", "freeze", "inactive"])
def test_recheck_before_reveal_and_payment_after_approval(session, account, reason):
    user, partner = account
    row = partners.request_payout(session, user)
    partners.set_payout_status(session, row.id, "approved", actor=OWNER)
    # Retain ORM instances to exercise a second session committing new state.
    sale = session.scalar(select(PartnerAccrual))
    session.commit()
    with db.SessionLocal() as other:
        if reason == "refund":
            partners.cancel_accrual(other, sale.order_id)
        elif reason == "freeze":
            other.get(Partner, partner.id).payouts_frozen = True
        else:
            other.get(Partner, partner.id).status = "rejected"
        other.commit()
    with pytest.raises(ServiceError) as err:
        partners.payout_destination(session, row.id, actor=OWNER)
    assert err.value.status == 409
    with pytest.raises(ServiceError) as err:
        partners.set_payout_status(session, row.id, "paid", actor=OWNER)
    assert err.value.status == 409
    assert not session.scalar(select(AuditEntry.id).where(AuditEntry.action == "payout.destination"))
    partners.set_payout_status(session, row.id, "rejected", actor=OWNER)
    box = partners.balances(session, partner.id)
    assert box["paid"] == box["debt"] == box["reserved"] == "0.00"


def test_concurrent_partial_requests_and_duplicate_paid_are_serialized(session, account):
    user, partner = account
    user_id = user.id
    gate = Barrier(2)

    def submit(_):
        with db.SessionLocal() as conn:
            actor = conn.get(User, user_id)
            gate.wait(timeout=5)
            try:
                partners.request_payout(conn, actor, "1000.00")
                return "requested"
            except ServiceError:
                return "blocked"

    def pay(_):
        with db.SessionLocal() as conn:
            gate.wait(timeout=5)
            try:
                partners.set_payout_status(conn, payout_id, "paid", actor=OWNER)
                return "paid"
            except ServiceError:
                return "blocked"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, range(2))) == ["blocked", "requested"]
        payout_id, = session.scalars(select(PartnerPayout.id)).all()
        partners.set_payout_status(session, payout_id, "approved", actor=OWNER)
        assert sorted(pool.map(pay, range(2))) == ["blocked", "paid"]
    assert session.query(AuditEntry).filter_by(action="payout.paid").count() == 1
    assert partners.balances(session, partner.id)["available"] == "1500.00"


def test_destination_change_and_reservation_are_serialized(session, account):
    user, partner = account
    user_id = user.id
    gate = Barrier(2)
    new_number = "+70000005678"

    def race(action):
        with db.SessionLocal() as conn:
            actor = conn.get(User, user_id)
            gate.wait(timeout=5)
            if action == "reserve":
                return partners.request_payout(conn, actor).requisites
            try:
                return partners.save_requisites(conn, actor, "sbp", new_number).payout_requisites
            except ServiceError as error:
                assert error.status == 400
                return DESTINATION

    with ThreadPoolExecutor(max_workers=2) as pool:
        saved, reserved = pool.map(race, ("save", "reserve"))
    session.refresh(partner)
    assert partner.payout_requisites == saved == reserved
