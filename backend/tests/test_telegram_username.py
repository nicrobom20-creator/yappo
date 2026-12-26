import hmac
import json
import time
from urllib.parse import urlencode

from sqlalchemy import select

from app import bot, db
from app.config import get_settings
from app.ids import DEMO_ID_BASE
from app.models import User
from app.services import get_or_create_user


def _init_data(token, **profile):
    user = {"id": 4189, "first_name": "Аня", **profile}
    fields = {"auth_date": str(int(time.time())), "user": json.dumps(user)}
    data = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
    fields["hash"] = hmac.digest(secret, data.encode(), "sha256").hex()
    return urlencode(fields)


def test_mini_app_updates_only_the_signed_telegram_profile(client, monkeypatch):
    token = "123456:TEST_TOKEN"
    monkeypatch.setattr(get_settings(), "bot_token", token)
    bot._load_start_note(4189, "old_name", "Аня")
    bot._load_start_note(4190, "neighbor", "Олег")

    def login(data):
        return client.post("/api/auth/telegram", json={"init_data": data})

    renamed = login(_init_data(token, username="new_name")).json()["user"]
    assert renamed["username"] == "new_name"
    assert login(_init_data("wrong-token")).status_code == 401
    with db.SessionLocal() as session:
        assert session.get(User, renamed["id"]).username == "new_name"

    removed = login(_init_data(token)).json()["user"]
    assert removed["public_id"] == renamed["public_id"]
    assert removed["username"] == ""
    with db.SessionLocal() as session:
        assert dict(session.execute(select(User.telegram_id, User.username)).all()) == {
            4189: "", 4190: "neighbor",
        }


def test_start_clears_removed_username_but_id_only_lookup_preserves_it(session):
    bot._load_start_note(4189, "old_name", "Аня")
    user, _ = get_or_create_user(session, 4189)
    assert user.username == "old_name"
    session.commit()
    bot._load_start_note(4189, "", "Аня")
    session.refresh(user)
    assert user.username == ""
    assert user.first_name == "Аня"


def test_synthetic_ids_never_gain_a_telegram_username(session):
    for synthetic_id in (-100, DEMO_ID_BASE):
        user, _ = get_or_create_user(session, synthetic_id, "alias", "Имя")
        assert user.username == ""
