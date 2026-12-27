"""One real application stack and a temporary database. No Telegram or banking network calls."""
from datetime import datetime, timedelta

from sqlalchemy import select

from app import db, partners, stars
from app.config import get_settings
from app.models import Admin, AuditEntry, Partner, PartnerAccrual, Payment
from app.payments import apply_payment_event
from app.security import sign_session
from app.services import get_or_create_user
from test_admin_miniapp import ADMIN, BOT, signed_init


def test_link_to_stars_renewal_and_rubles_through_manual_settlement(client, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "owner_telegram_id", 7722)
    monkeypatch.setattr(cfg, "admin_bot_token", ADMIN)
    monkeypatch.setattr(partners, "notify_owner", lambda *args: None)
    monkeypatch.setattr(partners, "notify_partner_event", lambda *args, **kwargs: None)
    day = datetime(2023, 1, 1)

    def headers(user, partner=False):
        token = sign_session(user.id, cfg.app_secret + (":partner-portal" if partner else ""))
        return {"Authorization": "Bearer " + token}

    with db.SessionLocal() as s:
        owner = headers(get_or_create_user(s, 7722)[0])
        helper = headers(get_or_create_user(s, 7723)[0])
        s.add(Admin(telegram_id=7723))
        creator = get_or_create_user(s, 7724)[0]
        portal = headers(creator, partner=True)
        account = Partner(user_id=creator.id, channel="Languages")
        s.add(account)
        s.flush()
        partners.review_partner(s, account.id, actor=7722, approve=True)
        link, = partners.partner_view(s, creator)["links"]
        buyer = get_or_create_user(s, 7725, start_param="p_" + link["code"])[0]
        s.add_all([
            Payment(user_id=buyer.id, order_id="stars", method="stars", currency="XTR", plan="month", amount="199"),
            Payment(user_id=buyer.id, order_id="rub", method="rollypay", currency="RUB", plan="year", amount="1999.00"),
        ])
        s.commit()
        for index in range(2):
            args = dict(telegram_id=7725, charge_id=f"charge{index}", payload="stars", total_amount=199,
                        currency="XTR", is_recurring=True, now=day + timedelta(days=index*30))
            assert stars.apply_stars_success(s, **args) == "ok"
            assert stars.apply_stars_success(s, **args) == "duplicate"
        event = dict(order_id="rub", payment_id="pay1", event_type="payment.paid", test=False,
                     amount="1999.00", currency="RUB", fee="199.90")
        assert apply_payment_event(s, event, now=day) == "ok"
        s.commit()
        assert apply_payment_event(s, event, now=day) == "duplicate"
        assert s.query(PartnerAccrual).count() == 3
        assert partners.balances(s, account.id, day + timedelta(days=14, microseconds=-1))["available"] == "0.00"
        assert partners.balances(s, account.id, day + timedelta(days=14))["available"] == "989.10"
    recipient = "+70000001234"
    profile = client.post("/api/partners/requisites", headers=portal,
                          json={"method": "sbp", "requisites": recipient}).json()
    assert profile["balances"]["available"] == "1078.65"
    assert profile["links"][0]["purchases"] == 3
    assert profile["links"][0]["earned"] == "1078.65"
    payout = client.post("/api/partners/payouts", headers=portal, json={})
    assert payout.is_success and recipient not in payout.text
    request, = payout.json()["items"]
    assert request["status"] == "requested"
    assert payout.json()["profile"]["balances"]["reserved"] == "1078.65"
    path = "/api/admin/partner-payouts/" + str(request["id"]) + "/"
    auth = {"init_data": signed_init(user_id=7722, token=ADMIN)}

    def destination(who=owner, body=auth):
        return client.post(path + "destination", headers=who, json=body)

    assert destination().status_code == 409
    assert client.post(path + "paid", headers=owner).status_code == 409
    assert client.post(path + "approve", headers=helper).status_code == 403
    reply = client.post(path + "approve", headers=owner)
    assert reply.is_success and recipient not in reply.text
    assert reply.json()["summary"]["owed"] == "1078.65"
    assert destination(portal).status_code == 401
    assert destination(helper).status_code == 403
    for uid, token in ((7723, ADMIN), (7722, BOT)):
        assert destination(body={"init_data": signed_init(user_id=uid, token=token)}).status_code == 403
    with monkeypatch.context() as mp:
        import time
        mp.setattr(time, "time", lambda: 1)
        stale = signed_init(user_id=7722, token=ADMIN)
    assert destination(body={"init_data": stale}).status_code == 403
    response = destination()
    assert response.is_success and response.json()["requisites"] == recipient
    assert "no-store" in response.headers["cache-control"]
    done = client.post(path + "paid", headers=owner)
    assert done.is_success and recipient not in done.text and done.json()["summary"]["owed"] == "0.00"
    assert not destination().is_success
    assert not client.post(path + "paid", headers=owner).is_success
    history = client.get("/api/partners/payouts", headers=portal)
    assert history.json()["items"][0]["status"] == "paid" and recipient not in history.text
    with db.SessionLocal() as s:
        assert s.query(AuditEntry).filter_by(action="payout.destination").count() == 1
        assert all(recipient not in a.detail for a in s.scalars(select(AuditEntry)))
        for result in ("ok", "duplicate"):
            assert stars.apply_stars_refund(s, charge_id="charge1", telegram_id=7725) == result
        balance = partners.balances(s, account.id)
        assert balance["debt"] == "89.55" and balance["paid"] == "1078.65"


def test_requisites_do_not_cross_fields_or_match_a_partial_number():
    p = Partner(payout_method="sbp", payout_requisites="+70000001234")
    assert partners._same_requisites(p, {"phone": "8 (000) 000-12-34", "account": "1234567890"})
    assert not partners._same_requisites(p, {"phone": "7000000", "account": "1234"})
    assert not partners._same_requisites(p, {"card": "****1234"})


def test_only_owner_can_resume_a_specific_reviewed_pause(client, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "owner_telegram_id", 7722)
    monkeypatch.setattr(cfg, "admin_bot_token", ADMIN)

    def headers(user):
        return {"Authorization": "Bearer " + sign_session(user.id, cfg.app_secret)}

    with db.SessionLocal() as s:
        owner = headers(get_or_create_user(s, 7722)[0])
        helper = headers(get_or_create_user(s, 7723)[0])
        s.add(Admin(telegram_id=7723))
        creator = get_or_create_user(s, 7724)[0]
        account = Partner(user_id=creator.id, status="active", channel="Languages",
                          payouts_frozen=True, fraud_note="Первая проверка")
        s.add(account)
        s.commit()
        original = partners.balances(s, account.id)
        path = f"/api/admin/partners/{account.id}/resume-payouts"
        body = {"init_data": signed_init(user_id=7722, token=ADMIN), "reviewed": True, "review_id": ""}
        assert client.post(path, headers=helper, json=body).status_code == 403
        assert client.post(path, headers=owner, json={**body, "init_data": ""}).status_code == 403
        assert client.post(path, headers=owner, json={**body, "reviewed": False}).status_code == 422
        partners._freeze(account, "Повторная проверка")
        s.commit()
        assert client.post(path, headers=owner, json=body).status_code == 409
        profile = client.get("/api/admin/partners", headers=owner).json()["partners"][0]
        body["review_id"] = profile["payout_review_id"]
        assert body["review_id"] and profile["frozen"]
        assert "payout_review_id" not in partners.partner_view(s, creator)
        response = client.post(path, headers=owner, json=body)
        assert response.is_success and not response.json()["partners"][0]["frozen"]
        assert client.post(path, headers=owner, json=body).status_code == 409
        assert partners.balances(s, account.id) == original
        log = s.query(AuditEntry).filter_by(action="partner.resume").one()
        assert log.target == account.id and log.actor == 7722 and log.detail == "Повторная проверка"
        # This session loaded the old freeze before another session reviewed it.
        partners._freeze(account, "Повторная проверка")
        s.commit()
        s.refresh(account)
        assert account.payouts_frozen and account.payout_review_id != body["review_id"]


def test_upgrade_does_not_reprice_or_unfreeze_legacy_rows():
    from sqlalchemy import create_engine, text

    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE partners (id INTEGER PRIMARY KEY, payouts_frozen INTEGER)"))
        conn.execute(text("INSERT INTO partners VALUES (1, 1)"))
        conn.execute(text("CREATE TABLE partner_accruals (id INTEGER PRIMARY KEY, share VARCHAR(16))"))
        conn.execute(text("INSERT INTO partner_accruals VALUES (1, '94.50')"))
    for _ in range(2):
        db._migrate_partners(engine)
    with engine.connect() as conn:
        assert tuple(conn.execute(text("SELECT payouts_frozen, payout_review_id FROM partners")).one()) == (1, "")
        row = conn.execute(text("SELECT share, pending_fee_share_rate FROM partner_accruals")).one()
        assert tuple(row) == ("94.50", None)
