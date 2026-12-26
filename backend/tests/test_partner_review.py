"""Owner notification and administrative snapshots use synthetic contacts only."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine, select, text

from app import admin_bot, db, partners
from app.admin_service import Access
from app.config import get_settings
from app.models import AuditEntry, Partner, PartnerLink, User
from app.partner_review import render_application
from app.services import ServiceError


def applicant(session):
    user = User(telegram_id=55112233, username="testing_author", first_name="Ася <b>тест</b>",
                public_id="YP-AA1234", referral_code="TestKit")
    session.add(user)
    session.flush()
    row = Partner(user_id=user.id, channel="English <i>Daily</i>\n\u202e",
                  channel_url="https://t.me/eng_test", audience=18700,
                  promotion="Подборка & обзор " + "о"*250 + " конец", email="test@example.test",
                  password_hash="do-not-return-hash", payout_requisites="do-not-return-details",
                  code_hash="do-not-return-code", notify_token="do-not-return-token")
    session.add(row)
    session.commit()
    return row, user


def test_private_owner_notice_includes_review_details_only(session, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "admin_bot_token", "local-test")
    monkeypatch.setattr(cfg, "owner_telegram_id", 98123)
    seen = []
    def send(url, *, json, timeout):
        seen.append(json)
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr(partners.httpx, "post", send)
    row, user = applicant(session)
    partners.notify_application(row, user)
    payload, = seen
    assert payload["chat_id"] == 98123 and payload["protect_content"] and payload["parse_mode"] == "HTML"
    assert payload["link_preview_options"]["is_disabled"]
    assert all(value in payload["text"] for value in ("18 700", "10–50 тыс.", "https://t.me/eng_test",
        "Подборка &amp; обзор", "конец", "test@example.test", "не подтверждена", "@testing_author",
        "55112233", "YP-AA1234", "UTC", "Ася &lt;b&gt;", "English &lt;i&gt;"))
    assert "\u202e" not in payload["text"]
    assert [b["callback_data"] for line in payload["reply_markup"]["inline_keyboard"] for b in line] == [
        f"pa:view:{row.id}:1", f"pa:ok:{row.id}:1", f"pa:no:{row.id}:1"]
    view = partners.admin_snapshot(session)["partners"][0]
    assert view["application_number"] == 1
    assert view["promotion"].endswith("конец") and view["email"] == "test@example.test"
    assert "do-not-return" not in str((payload, view))
    for ident in (0, -4321):
        monkeypatch.setattr(cfg, "owner_telegram_id", ident)
        partners.notify_application(row, user)
    assert len(seen) == 1


def test_web_only_application_and_repeat_cannot_reuse_old_approval(session):
    row, user = applicant(session)
    user.telegram_id = -18012
    row.email_verified = True
    row.channel_url = "https://not-telegram.example/"
    row.application_number = 2
    session.commit()
    message, markup = render_application(row, user)
    assert "Повторная" in message and "Почта · подтверждена" in message
    assert "testing_author" not in message and "-18012" not in message and "not-telegram" not in message
    assert markup[1][0]["callback_data"] == f"pa:ok:{row.id}:2"
    for version in (0, 1):
        with pytest.raises(ServiceError) as err:
            partners.review_partner(session, row.id, actor=81, approve=True, expected_version=version)
        assert err.value.status == 409
    assert row.status == "pending" and session.scalar(select(PartnerLink)) is None
    access = Access(telegram_id=81, role="owner", can_invite=True)
    query = SimpleNamespace(from_user=SimpleNamespace(id=81), message=None, answer=AsyncMock(), data="")
    for suffix in ("", ":1", ":bad"):
        query.data = f"pa:ok:{row.id}" + suffix
        asyncio.run(admin_bot.partner_buttons(query, session, access))
        assert row.status == "pending"
    query.data = f"pa:ok:{row.id}:2"
    for _ in range(2):
        asyncio.run(admin_bot.partner_buttons(query, session, access))
    assert row.status == "active" and render_application(row, user)[1] == []
    assert session.query(PartnerLink).count() == session.query(AuditEntry).count() == 1


def test_additive_schema_preserves_old_partner_records():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE partners (id INTEGER PRIMARY KEY, channel VARCHAR(128))"))
        conn.execute(text("INSERT INTO partners VALUES (1, 'Old')"))
    for _ in range(2):
        db._migrate_partners(engine)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT channel, application_number, channel_url, promotion, submitted_at FROM partners")).one()
        assert tuple(row) == ("Old", 0, "", "", None)


def test_legacy_phone_contact_is_distinct_from_telegram_profile(session):
    row, user = applicant(session)
    user.telegram_id = -4500
    row.phone = "+70000000000"
    row.verified_telegram_id = 123456789
    assert "123456789" not in render_application(row, user)[0]
    row.phone_verified = True
    session.commit()
    text, _ = render_application(row, user)
    assert "ID контакта" in text and "123456789" in text and row.phone not in text
    assert "testing_author" not in text
    item = partners.admin_snapshot(session)["partners"][0]
    assert item["contact_telegram_id"] == 123456789 and not item["telegram_id"]
