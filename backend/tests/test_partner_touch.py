"""Partner links through the portal, learner bot and signed Mini App login, offline."""
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import select

from app import db, partners, promo
from app.config import get_settings
from app.models import Partner, PartnerAccrual, PartnerClick, Payment, PromoRedemption, User
from app.payments import apply_payment_event
from app.security import sign_session
from app.services import ServiceError, demo_telegram_id, get_or_create_user
from test_learner_webhook import deliver  # Reuse the local aiogram transport fixture.
from test_prod_auth import signed_init


def _approved(session):
    owner, _ = get_or_create_user(session, 7001)
    partner = Partner(user_id=owner.id, channel="Languages", email="owner@example.test")
    session.add(partner)
    session.flush()
    partners.review_partner(session, partner.id, approve=True, actor=42)
    primary, = partners.partner_view(session, owner)["links"]
    return owner, partner, primary


def _payload(link):
    url = urlsplit(link["url"])
    assert (url.scheme, url.netloc, url.path) == ("https", "t.me", "/YappoLang_Bot")
    assert parse_qs(url.query) == {"start": ["p_" + link["code"]]}
    return parse_qs(url.query)["start"][0]


def test_portal_link_to_bot_and_mini_app_then_repeat_payments(client, deliver):
    cfg = get_settings()
    with db.SessionLocal() as session:
        owner, partner, primary = _approved(session)
        auth = {"Authorization": "Bearer " + sign_session(owner.id, cfg.app_secret + ":partner-portal")}
    created = client.post("/api/partners/links", headers=auth, json={"title": "Пост"})
    assert created.is_success
    campaign = created.json()["links"][-1]
    assert campaign["id"] != primary["id"]
    start = _payload(campaign)
    for _ in range(2):
        reply, = deliver(text="/start " + start)
        assert reply.reply_markup.inline_keyboard[0][0].web_app
    # Clicking the bot's WebApp button can omit start_param. Later links
    # cannot move an existing buyer. A direct, signed first launch also works.
    for uid, payload in ((7611, ""), (7611, _payload(primary)), (7612, _payload(primary))):
        data = signed_init(user_id=uid, start_param=payload, token=cfg.bot_token)
        assert client.post("/api/auth/telegram", json={"init_data": data}).is_success
    with db.SessionLocal() as session:
        buyer = session.scalar(select(User).where(User.telegram_id == 7611))
        assert (buyer.partner_id, buyer.partner_link_id) == (partner.id, campaign["id"])
        for order in ("first", "renewal"):
            session.add(Payment(user_id=buyer.id, order_id=order, plan="month", amount="199.00",
                                currency="RUB", status="pending", method="rollypay", days=30, is_test=False))
            session.commit()
            event = dict(event_type="payment.paid", order_id=order, payment_id="pay-" + order,
                         amount="199.00", currency="RUB", fee="19.90", test=False)
            assert apply_payment_event(session, event) == "ok"
            session.commit()
            assert apply_payment_event(session, event) == "duplicate"
    stats = client.get("/api/partners/me?period=card", headers=auth).json()
    first, second = stats["links"]
    assert (first["clicks"], first["signups"], first["purchases"]) == (2, 1, 0)
    assert (second["clicks"], second["signups"], second["purchases"]) == (1, 1, 2)
    assert second["earned"] == stats["balances"]["held"] == "179.10"


def test_demo_cannot_consume_promo_or_distort_partnership(session):
    owner, partner, primary = _approved(session)
    promo.create_partner_code(session, owner, "SCHOOL")
    for i in range(partners.FRAUD_SIGNUPS_PER_DAY + 1):
        demo, _ = get_or_create_user(session, demo_telegram_id(f"demo-device-{i}"), start_param=_payload(primary))
        session.commit()
        assert not demo.partner_id and not demo.partner_link_id
    assert not partner.payouts_frozen
    assert not session.scalar(select(PartnerClick.id))
    with pytest.raises(ServiceError) as err:
        promo.redeem_promo(session, demo, "SCHOOL")
    assert err.value.status == 403
    assert not session.scalar(select(PromoRedemption.id))
    # Even a historical demo attribution must not generate an accrual.
    demo.partner_id = partner.id
    payment = Payment(user_id=demo.id, order_id="demo", status="paid", amount="199.00", plan="month")
    assert partners.accrue_for_payment(session, payment, demo) == "skip"


def test_verified_contact_and_owner_are_not_their_own_signups(session):
    owner, partner, primary = _approved(session)
    partner.verified_telegram_id = 7200
    session.commit()
    promo.create_partner_code(session, owner, "SCHOOL")
    for uid in (owner.telegram_id, partner.verified_telegram_id):
        user, _ = get_or_create_user(session, uid, start_param=_payload(primary))
        session.commit()
        assert not user.partner_id
        with pytest.raises(ServiceError) as err:
            promo.redeem_promo(session, user, "SCHOOL")
        assert err.value.status == 400
    assert not session.scalar(select(PartnerClick.id))
    assert not session.scalar(select(PromoRedemption.id))


def test_linked_buyer_identity_is_rechecked_before_payment(session):
    owner, partner, primary = _approved(session)
    buyer, _ = get_or_create_user(session, 7400, start_param=_payload(primary))
    session.commit()
    payment = Payment(user_id=buyer.id, order_id="sale", status="paid", amount="199.00", plan="month")
    unrelated_order = Payment(user_id=owner.id, order_id="other", status="paid", amount="199.00", plan="month")
    assert partners.accrue_for_payment(session, unrelated_order, buyer) == "skip"
    buyer.email = partner.email.upper()
    assert partners.accrue_for_payment(session, payment, buyer) == "skip"
    buyer.email = "learner@example.test"
    partner.verified_telegram_id = buyer.telegram_id
    assert partners.accrue_for_payment(session, payment, buyer) == "skip"
    partner.verified_telegram_id = None
    assert not session.scalar(select(PartnerAccrual.id))
    assert partners.accrue_for_payment(session, payment, buyer) == "ok"


def test_friend_invitation_keeps_credit_when_claiming_a_promo(session):
    owner, _, primary = _approved(session)
    promo.create_partner_code(session, owner, "SCHOOL")
    friend, _ = get_or_create_user(session, 7301)
    pupil, _ = get_or_create_user(session, 7302, start_param="ref_" + friend.referral_code)
    session.commit()
    get_or_create_user(session, 7302, start_param=_payload(primary))
    result = promo.redeem_promo(session, pupil, "SCHOOL")
    assert result["reward"]["coins"] > 0 and result["attributed"] is False
    assert pupil.referred_by_id == friend.id
    assert not pupil.partner_id and not pupil.partner_link_id
    assert session.scalar(select(PromoRedemption)).attributed is False


def test_real_signup_spike_threshold_excludes_historical_demo_with_autoflush_disabled(session):
    _, partner, primary = _approved(session)
    legacy, _ = get_or_create_user(session, demo_telegram_id("legacy-demo"))
    legacy.partner_id = partner.id
    session.commit()
    with session.no_autoflush:
        for n in range(partners.FRAUD_SIGNUPS_PER_DAY):
            assert not partner.payouts_frozen
            get_or_create_user(session, 8000 + n, start_param=_payload(primary))
            session.commit()
    assert partner.payouts_frozen
    assert partner.fraud_note == "Слишком много регистраций за сутки"
