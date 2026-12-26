"""Both sign-up flows, including Telegram + cookie isolation and e-mail recovery."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app import db, partner_auth, partners
from app.config import get_settings
from app.models import Partner, User
from app.security import sign_session
from app.services import ServiceError


ROOT = "/api/partners"
FORM = dict(channel="English Daily", channel_url="@EnglishDaily", promotion="Уроки и анонсы",
            audience=1500, email="Daily@Example.test", password="YappoNightWalk-42")
NEW_PASSWORD = "Another-Night-42"


@pytest.fixture
def messages(monkeypatch):
    monkeypatch.setattr(get_settings(), "partner_require_verified_email", True)
    codes = iter(f"{i:06}" for i in range(20))
    mail, notices = [], []
    monkeypatch.setattr(partner_auth, "_new_code", lambda: next(codes))
    monkeypatch.setattr(partner_auth, "send_email", lambda to, _, body: mail.append((to, body)) or True)
    monkeypatch.setattr(partners, "notify_application", lambda row, user, repeat=False:
                        notices.append((row.id, user.id, repeat, row.application_number)))
    return mail, notices


def _form(client):
    return {"x-csrf-token": client.get(ROOT + "/offer").json()["csrf"]}


def _telegram(uid=1):
    with db.SessionLocal() as session:
        session.add(User(id=uid, telegram_id=77000 + uid, username="testuser", referral_code=f"tg{uid}"))
        session.commit()
    return {"Authorization": "Bearer " + sign_session(uid, get_settings().app_secret + ":partner-portal")}


def _reject(uid):
    with db.SessionLocal() as session:
        partner = session.scalar(select(Partner).where(Partner.user_id == uid))
        partner.status = "rejected"
        session.commit()
        return partner


@pytest.mark.parametrize("endpoint", ["/register", "/apply"])
def test_account_requires_email_and_password_and_422_never_echoes_credentials(client, endpoint, messages):
    auth = _telegram() if endpoint == "/apply" else _form(client)
    for invalid in ({"email": ""}, {"password": ""}, {"password": "short"},
                    {"phone": "+79991234567", "email": ""}, {"channel_url": "https://t.me/abc/news"},
                    {"channel_url": "https://example.test/EnglishDaily"}, {"email": "x,y@a.test"}):
        response = client.post(ROOT + endpoint, json={**FORM, **invalid}, headers=auth)
        assert response.status_code == 400
        assert FORM["password"] not in response.text
    for invalid in ({"audience": -1}, {"audience": 10**9 + 1}, {"audience": True}, {"promotion": "a" * 301},
                    {"password": FORM["password"] * 9}, {"channel_url": "x" * 161}):
        response = client.post(ROOT + endpoint, json={**FORM, **invalid}, headers=auth)
        assert response.status_code == 422 and FORM["password"] not in response.text
    missing = client.post(ROOT + endpoint, json={"password": FORM["password"]}, headers=auth)
    assert missing.status_code == 422 and FORM["password"] not in missing.text
    assert messages == ([], [])


def test_telegram_registration_does_not_change_learner_or_grant_learner_session(client, messages):
    auth = _telegram()
    assert client.get(ROOT + "/me", headers=auth).json()["has_credentials"] is False
    result = client.post(ROOT + "/apply", headers=auth, json=FORM)
    assert result.status_code == 200 and result.json()["need"] == "email"
    assert "yappo_partner" not in result.cookies and FORM["password"] not in result.text
    for profile in (result.json(), client.get(ROOT + "/me", headers=auth).json()):
        assert profile["has_credentials"] and not profile["email_verified"]
        assert profile["channel_url"] == "https://t.me/EnglishDaily"
        assert profile["promotion"] == FORM["promotion"] and profile["audience"] == 1500
        assert "password_hash" not in profile and "code_hash" not in profile
    with db.SessionLocal() as session:
        owner = session.get(User, 1)
        assert not owner.email and not owner.password_hash
        assert session.scalar(select(func.count(User.id))) == 1
        assert session.scalar(select(Partner)).user_id == owner.id
    login = client.post(ROOT + "/login", headers=_form(client),
                        json={"login": FORM["email"], "password": FORM["password"]})
    assert login.status_code == 200
    assert client.get(ROOT + "/me").json()["channel"] == FORM["channel"]
    for path in ("/api/me", "/api/admin/stats"):
        assert client.get(path).status_code == 401
    duplicate = client.post(ROOT + "/register", headers=_form(client), json={**FORM, "email": "daily@example.test"})
    assert duplicate.status_code == 409
    assert client.post(ROOT + "/apply", headers=_telegram(2), json=FORM).status_code == 409
    assert result.json()["email_verification_required"] and not messages[1]


def test_verification_follows_selected_identity_and_unverified_telegram_cannot_reset(client, messages, monkeypatch):
    mail, notices = messages
    auth = _telegram()
    assert client.post(ROOT + "/apply", headers=auth, json=FORM).is_success
    other = {**FORM, "email": "cookie@example.test", "channel_url": "t.me/cookie/"}
    created = client.post(ROOT + "/register", headers=_form(client), json=other)
    assert created.is_success
    csrf = {"x-csrf-token": created.json()["csrf"]}
    assert client.get(ROOT + "/me").json()["channel_url"] == "https://t.me/cookie"
    assert client.post(ROOT + "/resend").status_code == 403
    assert client.post(ROOT + "/resend", headers={"Authorization": "Bearer invalid"}).status_code == 401
    retry = client.post(ROOT + "/resend", headers=auth)
    assert retry.status_code == 429 and 0 < retry.json()["detail"]["resend_after"] <= 60
    assert len(mail) == 2 and not notices
    now = partner_auth.naive_utc() + timedelta(seconds=61)
    monkeypatch.setattr(partner_auth, "naive_utc", lambda moment=None: moment or now)
    assert client.post(ROOT + "/resend", headers=auth).is_success
    assert [m[0] for m in mail] == ["daily@example.test", "cookie@example.test", "daily@example.test"]
    recovery = {"login": FORM["email"]}
    assert client.post(ROOT + "/password/forgot", headers=_form(client), json=recovery).is_success
    assert len(mail) == 3  # Recovery cannot replace a pending verification.
    new = {**recovery, "password": NEW_PASSWORD}
    assert client.post(ROOT + "/password/reset", headers=_form(client), json={**new, "code": "000002"}).status_code == 400
    for code in ("000000", "000001"):
        assert client.post(ROOT + "/verify-email", headers=auth, json={"code": code}).status_code == 400
    assert client.post(ROOT + "/verify-email", headers=auth, json={"code": "000002"}).is_success
    assert client.get(ROOT + "/me", headers=auth).json()["email_verified"]
    assert not client.get(ROOT + "/me").json()["email_verified"]
    assert client.post(ROOT + "/verify-email", headers=csrf, json={"code": "000001"}).is_success
    assert client.post(ROOT + "/password/forgot", headers=_form(client), json=recovery).is_success
    assert len(mail) == 4 and len(notices) == 2
    assert client.post(ROOT + "/password/reset", headers=_form(client), json={**new, "code": "000003"}).is_success
    assert client.post(ROOT + "/login", headers=_form(client), json=new).is_success


def test_repeat_after_rejection_reuses_credentials_and_notifies_once(client, messages):
    auth = _telegram()
    with db.SessionLocal() as session:
        session.add(Partner(user_id=1, status="rejected", application_number=0))
        session.commit()
    assert client.post(ROOT + "/apply", headers=auth, json={"channel": "Legacy"}).status_code == 400
    assert client.post(ROOT + "/apply", headers=auth, json=FORM).is_success
    assert client.post(ROOT + "/verify-email", headers=auth, json={"code": "000000"}).is_success
    initial = _reject(1)
    assert initial.application_number == 2 and initial.submitted_at
    changed = {"channel": "Updated", "email": "other@example.test", "password": NEW_PASSWORD}
    resubmitted = client.post(ROOT + "/apply", headers=auth, json=changed)
    assert resubmitted.is_success and resubmitted.json()["email"] == initial.email
    assert client.post(ROOT + "/apply", headers=auth, json=FORM).is_success
    with db.SessionLocal() as session:
        row = session.scalar(select(Partner))
        assert row.id == initial.id and row.password_hash == initial.password_hash
        assert row.application_number == 3 and row.channel == "Updated"
    assert len(messages[0]) == 1
    assert messages[1] == [(initial.id, 1, True, 2), (initial.id, 1, True, 3)]


def test_cookie_repeat_with_no_password_and_expired_challenges(client, messages, monkeypatch):
    created = client.post(ROOT + "/register", headers=_form(client), json=FORM)
    auth = {"x-csrf-token": created.json()["csrf"]}
    with db.SessionLocal() as session:
        uid = session.scalar(select(Partner.user_id))
    original = _reject(uid)
    form = {"channel": "Second attempt", "promotion": "Updated"}
    assert client.post(ROOT + "/apply", json=form).status_code == 403
    result = client.post(ROOT + "/apply", json=form, headers=auth)
    assert result.is_success and result.json()["has_credentials"]
    assert result.json()["email"] == original.email and result.json()["status"] == "pending"
    assert len(messages[0]) == 1 and not messages[1]

    now = partner_auth.naive_utc() + timedelta(minutes=16)
    monkeypatch.setattr(partner_auth, "naive_utc", lambda moment=None: moment or now)
    assert client.post(ROOT + "/verify-email", json={"code": "000000"}, headers=auth).status_code == 400
    assert client.post(ROOT + "/resend", headers=auth).is_success
    for _ in range(5):
        assert client.post(ROOT + "/verify-email", json={"code": "121212"}, headers=auth).status_code == 400
    assert client.post(ROOT + "/verify-email", json={"code": "000001"}, headers=auth).status_code == 400
    assert client.post(ROOT + "/resend", headers=auth).status_code == 429
    now += timedelta(seconds=61)
    assert client.post(ROOT + "/resend", headers=auth).is_success
    assert client.post(ROOT + "/verify-email", json={"code": "000002"}, headers=auth).is_success
    assert client.post(ROOT + "/verify-email", json={"code": "000002"}, headers=auth).status_code == 400
    assert messages[1] == [(original.id, original.user_id, True, 2)]


def test_missing_smtp_does_not_invent_email_confirmation_or_lose_application(client, messages, monkeypatch):
    auth = _telegram()
    monkeypatch.setattr(partner_auth, "send_email", lambda *_: False)
    result = client.post(ROOT + "/apply", headers=auth, json=FORM)
    assert result.json()["need"] == "owner" and result.json()["hint"]
    assert result.json()["has_credentials"] and not result.json()["email_verified"]
    assert result.json()["email_verification_required"] and 0 < result.json()["resend_after"] <= 60
    assert client.post(ROOT + "/verify-email", headers=auth, json={"code": "000000"}).status_code == 400
    assert client.post(ROOT + "/resend", headers=auth).status_code == 429
    assert not messages[1]


def test_concurrent_email_claim_cannot_create_two_accounts(session, messages):
    session.add(User(id=1, telegram_id=77001, referral_code="learner"))
    session.commit()
    ready = Barrier(2)

    def register(telegram):
        with db.SessionLocal() as conn:
            learner = conn.get(User, 1) if telegram else None
            ready.wait(timeout=10)
            try:
                payload = {**FORM, "email": FORM["email"].lower()} if telegram else FORM
                partner_auth.submit_application(conn, learner, **payload)
                return 200
            except ServiceError as error:
                return error.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(register, [True, False])) == [200, 409]
    assert session.scalar(select(func.count(Partner.id))) == 1
    assert len(messages[0]) == 1 and not messages[1]

@pytest.mark.parametrize("endpoint", ["/register", "/apply"])
def test_only_verified_applications_reach_owner_and_allow_approval(client, messages, endpoint):
    from app.partner_review import render_application
    from app.models import PartnerLink

    auth = _telegram() if endpoint == "/apply" else _form(client)
    result = client.post(ROOT + endpoint, headers=auth, json=FORM)
    assert result.is_success and result.json()["email_verification_required"]
    assert not messages[1] and "000000" not in result.text
    if endpoint == "/register":
        auth = {"x-csrf-token": result.json()["csrf"]}
    with db.SessionLocal() as session:
        partner = session.scalar(select(Partner))
        assert not partner.email_verified and partner.code_hash != "000000"
        text, keyboard = render_application(partner, session.get(User, partner.user_id))
        assert "после проверки кода" in text and "pa:ok" not in str(keyboard)
        with pytest.raises(ServiceError) as err:
            partners.review_partner(session, partner.id, approve=True, actor=801, expected_version=1)
        assert err.value.status == 409 and not session.scalar(select(PartnerLink.id))

    assert client.post(ROOT + "/verify-email", json={"code": "000000"}, headers=auth).is_success
    assert client.post(ROOT + "/verify-email", json={"code": "000000"}, headers=auth).status_code == 400
    assert len(messages[1]) == 1
    me = client.get(ROOT + "/me", headers=auth).json()
    assert me["email_verified"] and not me["email_verification_required"] and not me["resend_after"]
    with db.SessionLocal() as session:
        partner = session.scalar(select(Partner))
        text, keyboard = render_application(partner, session.get(User, partner.user_id))
        assert "Почта · подтверждена" in text and "pa:ok" in str(keyboard)
        partners.review_partner(session, partner.id, approve=True, actor=801, expected_version=1)
        assert session.query(PartnerLink).count() == 1


@pytest.mark.parametrize("endpoint", ["/register", "/apply"])
def test_direct_review_by_default_with_or_without_a_mail_provider(client, monkeypatch, endpoint):
    from app.partner_review import render_application
    from app.models import PartnerLink

    assert get_settings().partner_require_verified_email is False
    monkeypatch.setattr(partner_auth, "smtp_configured", lambda: endpoint == "/apply")
    monkeypatch.setattr(partner_auth, "_new_code", lambda: pytest.fail("No code should be generated"))
    monkeypatch.setattr(partner_auth, "send_email", lambda *_: pytest.fail("No email should be sent"))
    reviews = []
    monkeypatch.setattr(partners, "notify_application", lambda row, user, repeat=False:
                        reviews.append((row.id, row.application_number, repeat)))
    auth = _telegram() if endpoint == "/apply" else _form(client)
    result = client.post(ROOT + endpoint, headers=auth, json=FORM)
    assert result.is_success and result.json()["need"] == "review"
    assert result.json()["email_verification_required"] is False
    if endpoint == "/register":
        auth = {"x-csrf-token": result.json()["csrf"]}
    me = client.get(ROOT + "/me", headers=auth).json()
    assert me["status"] == "pending" and me["email"] == FORM["email"].lower()
    assert not me["email_verified"] and not me["email_verification_required"] and not me["resend_after"]
    assert client.post(ROOT + "/resend", headers=auth).json() == {"ok": True}
    assert client.post(ROOT + "/verify-email", headers=auth, json={"code": "123456"}).status_code == 400
    assert client.post(ROOT + "/apply", headers=auth, json=FORM).is_success
    assert len(reviews) == 1
    with db.SessionLocal() as session:
        p = session.scalar(select(Partner))
        assert not p.code_hash and not p.code_expires and not p.require_verified_email
        assert p.password_hash and p.password_hash != FORM["password"]
        msg, keys = render_application(p, session.get(User, p.user_id))
        assert "не подтверждена" in msg and "pa:ok" in str(keys) and FORM["password"] not in msg
        snapshot = partners.admin_snapshot(session)
        assert not snapshot["partners"][0]["email_verification_required"]
        assert snapshot["partners"][0]["password_set"] is True and "Пароль задан" in msg
        for value in (FORM["password"], p.password_hash, "password_hash"):
            assert value not in str((msg, keys, snapshot, result.json(), me))
        assert not session.scalar(select(PartnerLink.id))
        partners.review_partner(session, p.id, approve=False, actor=801, expected_version=1)
    assert client.post(ROOT + "/apply", headers=auth, json={"channel": "Second channel"}).is_success
    assert reviews == [(p.id, 1, False), (p.id, 2, True)]
    with db.SessionLocal() as session:
        partners.review_partner(session, p.id, approve=True, actor=801, expected_version=2)
        assert session.query(PartnerLink).count() == 1
    assert client.post(ROOT + "/password/forgot", headers=_form(client), json={"login": FORM["email"]}).is_success
    login = client.post(ROOT + "/login", headers=_form(client),
                        json={"login": FORM["email"], "password": FORM["password"]})
    assert login.is_success
    assert client.get(ROOT + "/me").json()["status"] == "active"


def test_pausing_verification_unblocks_a_pending_application_without_marking_it_verified(client, messages, monkeypatch):
    auth = _telegram()
    assert client.post(ROOT + "/apply", headers=auth, json=FORM).json()["email_verification_required"]
    monkeypatch.setattr(get_settings(), "partner_require_verified_email", False)
    me = client.get(ROOT + "/me", headers=auth).json()
    assert not me["email_verified"] and not me["email_verification_required"] and not me["resend_after"]
    with db.SessionLocal() as session:
        item = partners.admin_snapshot(session)["partners"][0]
        assert not item["email_verification_required"]
        row = partners.review_partner(session, item["id"], approve=True, actor=801)
        assert row.status == "active" and not row.email_verified
