from datetime import datetime, timedelta

import pytest

from app.models import Partner, User
from app.partner_auth import (
    begin_bot_contact,
    confirm_contact,
    confirm_email,
    hash_password,
    login_partner,
    password_error,
    password_matches,
    phone_link,
    register_partner,
    request_password_reset,
    reset_with_code,
)
from app.services import ServiceError


PASSWORD = "YappoNightWalk-42"


def test_password_policy_rejects_short_and_common():
    assert "12" in password_error("short")
    assert "известн" in password_error("unbelievable")
    assert password_error(PASSWORD) == ""


def test_password_hash_uses_bcrypt_cost_12():
    stored = hash_password(PASSWORD)
    assert stored.startswith("$2b$12$") or stored.startswith("$2a$12$")
    assert password_matches(PASSWORD, stored)
    assert not password_matches("YappoNightWalk-43", stored)


def test_register_email_and_confirm_code(session, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "partner_require_verified_email", True)
    sent = {}

    def fake_mail(to, subject, body):
        sent["to"] = to
        sent["body"] = body
        return True

    monkeypatch.setattr("app.partner_auth.send_email", fake_mail)
    monkeypatch.setattr("app.partner_auth.smtp_configured", lambda: True)
    result = register_partner(session, channel="English Daily", password=PASSWORD, email="daily@example.com", audience=1200)
    assert result["need"] == "email"
    partner = session.get(Partner, result["partner_id"])
    code = sent["body"].split()[-1] if "Код подтверждения:" not in sent["body"] else sent["body"].split("Код подтверждения: ")[1].split()[0]
    confirm_email(session, partner, code)
    session.refresh(partner)
    assert partner.email_verified is True
    logged = login_partner(session, "daily@example.com", PASSWORD)
    assert logged.id == partner.id


@pytest.fixture
def legacy_phone(session):
    user = User(telegram_id=-501, referral_code="phone501")
    session.add(user)
    session.flush()
    partner = Partner(user_id=user.id, channel="Phone Channel", phone="+79991234567",
                      password_hash=hash_password(PASSWORD))
    session.add(partner)
    session.commit()
    return partner


def test_new_phone_accounts_are_closed(session):
    with pytest.raises(ServiceError) as error:
        register_partner(session, channel="Phone Channel", password=PASSWORD, phone="8 999 123-45-67")
    assert error.value.status == 400


def test_legacy_phone_account_still_verifies_logs_in_and_resets(session, legacy_phone):
    partner = legacy_phone
    assert "pverify_" in phone_link(session, partner, "verify")

    token = partner.contact_token
    begin_bot_contact(session, token, 555, "verify")
    assert "не совпадает" in confirm_contact(session, 555, "+79990000000", 777)
    assert "подтверждён" in confirm_contact(session, 555, "89991234567", 777)
    session.refresh(partner)
    assert partner.phone_verified is True
    assert partner.verified_telegram_id == 777
    assert login_partner(session, "89991234567", PASSWORD).id == partner.id
    link = request_password_reset(session, "89991234567")
    assert link["need"] == "phone" and "preset_" in link["link"]
    begin_bot_contact(session, partner.contact_token, 555, "reset")
    text = confirm_contact(session, 555, partner.phone, 777)
    reset_with_code(session, partner.phone, text.split(": ")[1][:6], PASSWORD + "-new")
    assert login_partner(session, partner.phone, PASSWORD + "-new").id == partner.id


def test_lockout_after_five_failures(session, monkeypatch):
    monkeypatch.setattr("app.partner_auth.send_email", lambda *args, **kwargs: True)
    register_partner(session, channel="Lock Channel", password=PASSWORD, email="lock@example.com")
    now = datetime(2026, 12, 21, 12, 0)
    for _ in range(5):
        try:
            login_partner(session, "lock@example.com", "wrong-password-here", now=now)
            raise AssertionError("login should fail")
        except ServiceError as error:
            assert error.status == 401
    try:
        login_partner(session, "lock@example.com", PASSWORD, now=now)
        raise AssertionError("account should be locked")
    except ServiceError as error:
        assert error.status == 429
    partner = login_partner(session, "lock@example.com", PASSWORD, now=now + timedelta(minutes=16))
    assert partner.email == "lock@example.com"


def test_bot_descriptions_keep_pitch_and_fit_limits():
    from app.bot import PUBLIC_COMMANDS, bot_description, bot_short_description

    url = "https://yappo.example/partners"
    description = bot_description("https://yappo.example")
    short = bot_short_description("https://yappo.example")
    assert "Язык в Telegram" in description
    assert f"Стать партнёром и получать 50%: {url}" in description
    assert len(description) <= 512
    assert len(short) <= 120
    assert url in short
    assert any(item.command == "partner" for item in PUBLIC_COMMANDS)
    long_short = bot_short_description("https://" + ("a" * 140) + ".example")
    assert len(long_short) <= 120


def _csrf(client):
    offer = client.get("/api/partners/offer")
    assert offer.status_code == 200
    token = offer.json()["csrf"]
    return {"x-csrf-token": token}


def test_register_login_cookies_and_csrf(client, monkeypatch):
    monkeypatch.setattr("app.partner_auth.send_email", lambda *args, **kwargs: False)
    denied = client.post("/api/partners/register", json={
        "channel": "Daily",
        "email": "csrf@example.com",
        "password": PASSWORD,
    })
    assert denied.status_code == 403
    headers = _csrf(client)
    created = client.post("/api/partners/register", json={
        "channel": "Daily",
        "email": "csrf@example.com",
        "password": PASSWORD,
        "audience": 10,
    }, headers=headers)
    assert created.status_code == 200, created.text
    assert "yappo_partner" in created.cookies
    me = client.get("/api/partners/me")
    assert me.status_code == 200
    assert me.json()["channel"] == "Daily"
    bare = client.post("/api/partners/logout")
    assert bare.status_code == 403
    csrf = created.json()["csrf"]
    left = client.post("/api/partners/logout", headers={"x-csrf-token": csrf})
    assert left.status_code == 200
    again = client.post("/api/partners/login", json={"login": "csrf@example.com", "password": PASSWORD}, headers=_csrf(client))
    assert again.status_code == 200


def test_cookie_does_not_authorize_learner_or_administration(client, monkeypatch):
    monkeypatch.setattr("app.partner_auth.send_email", lambda *args: False)
    response = client.post("/api/partners/register", json={
        "email":"cabinet@example.com", "channel":"Language club", "password": PASSWORD,
    }, headers=_csrf(client))
    assert response.is_success
    assert client.get("/api/partners/me").json()["channel"] == "Language club"
    for path in ("/api/me", "/api/admin/partners", "/api/admin/promo-codes", "/api/certificates"):
        assert client.get(path).status_code == 401
    assert client.post("/api/partners/links", json={"title":"test"}).status_code == 403
    assert client.post("/api/partners/payouts", json={"amount":"1000"}).status_code == 403
