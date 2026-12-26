import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from app.admin_service import signups_by_day
from app.config import get_settings
from app.models import ChannelPost, User
from app.security import sign_session

ADMIN = "999:ADMIN_TOKEN"
BOT = "123:MAIN_TOKEN"


def signed_init(*, user_id, token, name="Админ"):
    user = json.dumps({"id": user_id, "first_name": name, "username": "boss"}, separators=(",", ":"), ensure_ascii=False)
    fields = {"auth_date": str(int(time.time())), "query_id": "AAE", "user": user}
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_stranger_is_rejected_and_either_bot_token_opens_the_panel(client, monkeypatch):
    monkeypatch.setenv("OWNER_TELEGRAM_ID", "4242")
    monkeypatch.setenv("ADMIN_BOT_TOKEN", ADMIN)
    monkeypatch.setenv("BOT_TOKEN", BOT)
    get_settings.cache_clear()

    stranger = client.post("/api/auth/admin", json={"init_data": signed_init(user_id=777, token=ADMIN)})
    assert stranger.status_code == 403
    assert stranger.json()["detail"] == "Нет доступа"

    garbage = client.post("/api/auth/admin", json={"init_data": "auth_date=1&hash=nope"})
    assert garbage.status_code == 401

    owner = client.post("/api/auth/admin", json={"init_data": signed_init(user_id=4242, token=ADMIN)})
    assert owner.status_code == 200, owner.text
    assert owner.json()["user"]["access"]["role"] == "owner"

    via_main = client.post("/api/auth/admin", json={"init_data": signed_init(user_id=4242, token=BOT, name="Снова")})
    assert via_main.status_code == 200
    hidden = client.get("/api/admin/stats")
    assert hidden.status_code == 401


def test_signups_by_day_counts_real_days(session):
    now = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    today = User(telegram_id=8101, referral_code="d8101", first_name="Сегодня", created_at=datetime(2026, 12, 7, 9, 0))
    earlier = User(telegram_id=8102, referral_code="d8102", first_name="Раньше", created_at=datetime(2026, 12, 5, 9, 0))
    session.add_all([today, earlier])
    session.commit()
    series = signups_by_day(session, now=now)
    assert len(series) == 7
    assert series[-1] == {"date": "2026-12-07", "count": 1}
    assert series[-3] == {"date": "2026-12-05", "count": 1}
    assert series[0]["date"] == "2026-12-01"
    assert sum(item["count"] for item in series) == 2


def test_publish_uses_the_admin_bot_and_is_logged(client, monkeypatch):
    monkeypatch.setenv("OWNER_TELEGRAM_ID", "5151")
    monkeypatch.setenv("ADMIN_BOT_TOKEN", ADMIN)
    monkeypatch.setenv("YAPPO_CHANNEL", "@yappolang")
    get_settings.cache_clear()
    from app.db import SessionLocal

    database = SessionLocal()
    user = User(telegram_id=5151, referral_code="own5151", first_name="Владелец")
    database.add(user)
    database.commit()
    database.refresh(user)
    headers = {"Authorization": f"Bearer {sign_session(user.id, 'test-secret')}"}
    database.close()
    seen = []

    async def fake(token, method, data, files=None):
        seen.append({"token": token, "method": method, "data": data, "files": files})
        return {"ok": True, "result": {}}

    monkeypatch.setattr("app.admin_channel.telegram_method", fake)
    empty = client.post("/api/admin/channel/publish", headers=headers, data={"text": "  "})
    assert empty.status_code == 400

    for action in ("preview", "publish"):
        overflow = client.post(
            "/api/admin/channel/" + action, headers=headers, data={"text": "Я" * 1001},
            files={"photo": ("pic.jpg", b"jpeg-bytes", "image/jpeg")},
        )
        assert overflow.status_code == 400
    assert not seen

    preview = client.post("/api/admin/channel/preview", headers=headers, data={"text": "Черновик"})
    assert preview.status_code == 200, preview.text
    assert seen[-1]["method"] == "sendMessage"
    assert seen[-1]["data"]["chat_id"] == "5151"
    assert seen[-1]["token"] == ADMIN

    published = client.post(
        "/api/admin/channel/publish",
        headers=headers,
        data={"text": "Привет, канал"},
        files={"photo": ("pic.jpg", b"jpeg-bytes", "image/jpeg")},
    )
    assert published.status_code == 200, published.text
    assert published.json()["channel"] == "@yappolang"
    assert seen[-1]["method"] == "sendPhoto"
    assert seen[-1]["data"]["chat_id"] == "@yappolang"
    assert seen[-1]["data"]["caption"] == "Привет, канал"

    database = SessionLocal()
    rows = database.query(ChannelPost).order_by(ChannelPost.id).all()
    assert [row.kind for row in rows] == ["preview", "publish"]
    assert rows[1].channel == "@yappolang"
    assert rows[1].has_photo is True
    database.close()

    stranger = User(telegram_id=9, referral_code="nope9", first_name="Чужой")
    database = SessionLocal()
    database.add(stranger)
    database.commit()
    database.refresh(stranger)
    stranger_headers = {"Authorization": f"Bearer {sign_session(stranger.id, 'test-secret')}"}
    database.close()
    denied = client.post("/api/admin/channel/publish", headers=stranger_headers, data={"text": "нет"})
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Нет доступа"


def test_only_owner_can_read_application_and_only_password_status(client, monkeypatch):
    from app.db import SessionLocal
    from app.models import Admin, Partner

    cfg = get_settings()
    monkeypatch.setattr(cfg, "owner_telegram_id", 551155)
    monkeypatch.setattr(cfg, "admin_bot_token", ADMIN)
    with SessionLocal() as db:
        db.add(Admin(telegram_id=551156))
        author = User(telegram_id=551157, referral_code="applicant")
        db.add(author)
        db.flush()
        db.add(Partner(user_id=author.id, channel="English", email="private@example.test",
                       password_hash="never-return-this", status="pending"))
        db.commit()

    def partner_queue(tg):
        auth = client.post("/api/auth/admin", json={"init_data": signed_init(user_id=tg, token=ADMIN)})
        assert auth.is_success
        return client.get("/api/admin/partners", headers={"Authorization": "Bearer " + auth.json()["token"]})

    staff = partner_queue(551156)
    assert staff.status_code == 403 and "private@example.test" not in staff.text
    owner = partner_queue(551155)
    assert owner.is_success
    row, = owner.json()["partners"]
    assert row["password_set"] is True and row["email"] == "private@example.test"
    assert "password_hash" not in owner.text and "never-return-this" not in owner.text


def test_mail_check_limited_to_owner_and_only_configured_sender(client, monkeypatch):
    from app import partner_mail
    from app.models import Admin, AuditEntry
    from app.db import SessionLocal

    cfg = get_settings()
    monkeypatch.setattr(cfg, "owner_telegram_id", 551155)
    monkeypatch.setattr(cfg, "admin_bot_token", ADMIN)
    for field in ("gmail_client_id", "gmail_client_secret", "gmail_refresh_token"):
        monkeypatch.setattr(cfg, field, "test-secret-value")
    monkeypatch.setattr(cfg, "gmail_from", "private@example.test")
    with SessionLocal() as db:
        db.add(Admin(telegram_id=551156))
        db.commit()

    def login(tg):
        result = client.post("/api/auth/admin", json={"init_data": signed_init(user_id=tg, token=ADMIN)})
        return {"Authorization": "Bearer " + result.json()["token"]}

    owner, helper = login(551155), login(551156)
    out = []
    monkeypatch.setattr(partner_mail, "send_email", lambda *args: out.append(args) or True)
    path = "/api/admin/mail"
    assert client.get(path, headers=helper).status_code == 403
    assert client.post(path + "/test", headers=helper).status_code == 403
    info = client.get(path, headers=owner)
    assert info.json() == {"configured": True, "provider": "Gmail API", "mask": "p•••@example.test",
                           "verification_enabled": False}
    assert not out
    for _ in range(3):
        assert client.post(path + "/test", headers=owner, json={"to": "other@example.test"}).is_success
    assert [row[0] for row in out] == ["private@example.test"] * 3
    assert client.post(path + "/test", headers=owner).status_code == 429
    with SessionLocal() as db:
        assert db.query(AuditEntry).filter_by(action="mail.test", actor=551155).count() == 3
    monkeypatch.setattr(cfg, "gmail_refresh_token", "")
    assert not client.get(path, headers=owner).json()["configured"]
    assert client.post(path + "/test", headers=owner).status_code == 503
