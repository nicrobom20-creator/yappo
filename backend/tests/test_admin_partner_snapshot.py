"""Owner snapshot of open payouts. No Telegram requests or money transfers."""
from app.models import Partner, PartnerPayout, User
from app.partners import admin_snapshot


def _partner(session, code, **kwargs):
    user = User(telegram_id=code, username=f"user{code}", referral_code=f"inv{code}")
    session.add(user)
    session.flush()
    partner = Partner(user_id=user.id, channel=f"Канал {code}", status="active", **kwargs)
    session.add(partner)
    session.flush()
    return partner


def test_open_requests_survive_more_than_40_closed_payouts(session):
    partner = _partner(session, 100, payout_method="sbp", payout_requisites="+70000001234")
    pending = PartnerPayout(partner_id=partner.id, amount="1250.37", status="requested",
                            method="rub", requisites="4000000000009102")
    approved = PartnerPayout(partner_id=partner.id, amount="2030.00", status="approved",
                             method="sbp", requisites="+70000004321")
    session.add_all((pending, approved))
    session.flush()
    session.add_all(PartnerPayout(partner_id=partner.id, amount="1000.00",
                                  status="rejected" if i % 2 else "paid") for i in range(53))
    session.commit()
    data = admin_snapshot(session)
    rows = data["payouts"]
    assert data["summary"]["payout_requests"] == 2
    assert len(rows) == 42
    assert [row["id"] for row in rows[:2]] == [approved.id, pending.id]
    assert all(row["status"] in {"paid", "rejected"} for row in rows[2:])
    assert rows[0]["mask"] == "СБП · •••• 4321"
    assert rows[1]["mask"] == "Карта · •••• 9102"
    assert rows[1]["amount"] == "1250.37"
    assert not any(raw in str(data) for raw in (approved.requisites, pending.requisites, partner.payout_requisites))


def test_open_payouts_are_not_capped_or_duplicated(session):
    partner = _partner(session, 101)
    session.add_all(PartnerPayout(partner_id=partner.id, amount="1234.00",
                                  status="requested" if i % 2 else "approved") for i in range(47))
    session.commit()
    data = admin_snapshot(session)
    assert data["summary"]["payout_requests"] == len(data["payouts"]) == 47
    assert len({row["id"] for row in data["payouts"]}) == 47


def test_admin_snapshot_returns_manual_and_inferred_tiers(session):
    manual = _partner(session, 110, audience=250, audience_tier="top")
    inferred = _partner(session, 111, audience=70000)
    session.add(User(telegram_id=112, referral_code="p112", partner_id=manual.id))
    session.commit()
    data = admin_snapshot(session)
    rows = {row["id"]: row for row in data["partners"]}
    assert rows[manual.id]["audience_tier"] == rows[manual.id]["tier"] == "top"
    assert rows[manual.id]["username"] == "user110"
    assert rows[manual.id]["signups"] == 1
    assert rows[inferred.id]["audience_tier"] == ""
    assert rows[inferred.id]["tier"] == "large"
    assert rows[inferred.id]["signups"] == 0
    assert data["summary"]["payout_requests"] == 0


def test_return_during_reservation_reduces_actual_outstanding_balance(session):
    from datetime import datetime
    from app.models import PartnerAccrual
    from app.partners import cancel_accrual

    partner = _partner(session, 150)
    buyer = User(telegram_id=151, referral_code="p151", partner_id=partner.id)
    session.add(buyer)
    session.flush()
    for i in range(3):
        session.add(PartnerAccrual(partner_id=partner.id, user_id=buyer.id, order_id=f"order{i}",
                                   share="999.50", hold_until=datetime(2020, 1, 1)))
    session.add(PartnerPayout(partner_id=partner.id, amount="2000.00", status="approved",
                              method="sbp", requisites="+70000004321"))
    session.commit()
    assert admin_snapshot(session)["summary"]["owed"] == "2998.50"
    cancel_accrual(session, "order0")
    session.commit()
    view = admin_snapshot(session)
    assert view["summary"]["owed"] == view["partners"][0]["owed"] == "1999.00"
    assert view["partners"][0]["debt"] == "1.00"
    assert "1.00" in view["payouts"][0]["blocked"]
