"""Owner registration feed and profile contracts, using an isolated test database."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import event

from app import admin_directory, admin_service, db
from app.analytics import lesson_ids
from app.config import get_settings
from app.ids import DEMO_ID_BASE
from app.models import Admin, Payment, Progress, UsageDay, User
from app.security import sign_session
from app.services import ServiceError


NOW = datetime(2026, 4, 15, 12)
DAY = timedelta(days=1)
FEED = "/api/admin/directory"


def _headers(uid):
    return {"Authorization": f"Bearer {sign_session(uid, get_settings().app_secret)}"}


def _user(uid, tg, age, **fields):
    return User(id=uid, telegram_id=tg, created_at=NOW - age, referral_code=f"R{uid}",
                public_id=f"YP-AB{uid:04}", **fields)


@pytest.fixture
def panel(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "owner_telegram_id", 71001)
    monkeypatch.setattr(admin_directory, "naive_utc", lambda: NOW)
    monkeypatch.setattr(admin_service, "naive_utc", lambda: NOW)
    with db.SessionLocal() as session:
        session.add_all([
            _user(1, 71001, 60 * DAY),
            _user(2, 71002, 7 * DAY, username="VeraXlab", language="fr", onboarded=True,
                  last_study_at=NOW - DAY, premium_until=NOW),
            Admin(telegram_id=71002, can_invite=True),
            _user(3, 7800000001, DAY / 2, username="Vera_lab", first_name="Вера", language="en",
                  onboarded=True, last_study_at=NOW, premium_until=NOW + 7 * DAY, xp=85, coins=21,
                  email="vera@example.test", password_hash="hidden-hash", acquisition_source="ad_story",
                  consent_voice_at=NOW, cefr="A2", placement_level="A1"),
            _user(4, -71004, DAY, email="email@example.test", username="obsolete", language="en",
                  premium_until=NOW + 10 * DAY),
            _user(5, DEMO_ID_BASE, DAY / 4, username="guest", first_name="Гость", language="de",
                  onboarded=True, last_study_at=NOW, premium_until=NOW + DAY),
            _user(6, DEMO_ID_BASE + 1, 2 * DAY, email="linked@example.test", language="fr"),
        ])
        session.flush()
        first, second = lesson_ids()[:2]
        session.add_all([
            Progress(user_id=3, node_id=first, completed_at=NOW, mistakes=1),
            Progress(user_id=3, node_id=second, completed_at=NOW, mistakes=2),
            Progress(user_id=4, node_id="legacy-other", completed_at=NOW),
            Progress(user_id=5, node_id=first, completed_at=NOW),
            UsageDay(user_id=3, day=NOW.date(), chats=4, call_seconds=36),
            Payment(user_id=3, order_id="order-1", plan="month", currency="XTR", amount="199",
                    status="paid", method="stars", charge_id="hidden-charge", pay_url="hidden-link"),
        ])
        session.commit()
    return client


def _page(panel, **filters):
    response = panel.post(FEED, json=filters, headers=_headers(1))
    assert response.status_code == 200, response.text
    assert "no-store" in response.headers["cache-control"]
    return response.json()


def _ids(page):
    return [row["id"] for row in page["users"]]


def test_directory_and_full_profile_require_owner_even_with_invite_rights(panel):
    for headers, status in [({}, 401), (_headers(4), 403)]:
        for response in (panel.post(FEED, json={}, headers=headers),
                         panel.get("/api/admin/users/3", headers=headers)):
            assert response.status_code == status
            assert "Vera_lab" not in response.text
    invited = _headers(2)
    assert panel.post(FEED, json={"q": "@Vera"}, headers=invited).status_code == 403
    basic = panel.get("/api/admin/users/3", headers=invited)
    assert basic.status_code == 200
    assert not {"coins", "call_turns", "paid_stars", "voice_enabled", "recent_lessons"} & basic.json().keys()
    with db.SessionLocal() as session:
        access = admin_service.resolve_admin(session, 71002)
        assert access.can_invite
        with pytest.raises(ServiceError) as denied:
            admin_directory.directory(session, access, admin_directory.DirectoryIn())
        assert denied.value.status == 403
        admin_service.remove_admin(session, admin_service.resolve_admin(session, 71001), 71002)
        session.commit()
    assert panel.get("/api/admin/users/3", headers=invited).status_code == 403


def test_feed_identity_matches_detail_without_exposing_credentials_or_guest_ids(panel):
    page = _page(panel)
    assert _ids(page) == [6, 4, 3, 2, 1]
    assert page["total"] == 5 and page["before"] == page["after"] == 0
    for row in page["users"]:
        assert not {"email", "password_hash", "coins", "payments", "consent_voice_at"} & row.keys()
        if row["id"] in (4, 6):
            assert row["account"] == "email" and row["telegram_id"] is None and row["username"] == ""
    row = page["users"][2]
    assert row["telegram_id"] == 7800000001 and row["username"] == "Vera_lab"
    assert row["account"] == "telegram" and row["level"] == 2 and row["premium"]
    result = panel.get(f"/api/admin/users/{row['id']}", headers=_headers(1))
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    assert "hidden-" not in result.text
    detail = result.json()
    assert row.items() <= detail.items()
    assert detail["source_label"] == "Видео" and detail["email"] == "vera@example.test"
    assert detail["cefr"] == "A2" and detail["voice_enabled"] and detail["coins"] == 21
    assert detail["lessons_completed"] == len(detail["recent_lessons"]) == 2
    assert detail["lesson_mistakes"] == 3 and detail["chats"] == 4 and detail["call_turns"] == 3
    assert detail["paid_stars"] == 199 and detail["payments"][0]["currency"] == "XTR"
    assert panel.get("/api/admin/users/9999", headers=_headers(1)).status_code == 404


def test_segment_counts_match_dashboard_and_daily_series(panel):
    groups = {
        "all": [6, 4, 3, 2, 1], "today": [3], "week": [6, 4, 3, 2],
        "named": [3, 2], "unnamed": [1], "email": [6, 4], "active": [3, 2],
        "learned": [3], "newbie": [6, 4, 2, 1], "onboarded": [3, 2],
        "premium": [4, 3], "ending": [3],
    }
    stats = panel.get("/api/admin/stats", headers=_headers(1)).json()
    metrics = {"all": "users", "today": "new_today", "week": "new_7d", "named": "with_username",
               "active": "dau", "learned": "first_lesson_users", "onboarded": "onboarded", "premium": "premium"}
    for segment, expected in groups.items():
        page = _page(panel, segment=segment)
        assert _ids(page) == expected and page["total"] == len(expected), segment
        if segment in metrics:
            assert stats[metrics[segment]] == page["total"]
    assert stats["telegram"] == 3 and stats["languages"] == {"en": 2, "fr": 2}
    assert stats["completed_lessons"] == 2 and stats["first_lesson_percent"] == 20
    assert stats["stars_received"] == 199 and stats["revenue_rub"] == 0
    with db.SessionLocal() as session:
        days = admin_service.signups_by_day(session, days=8, now=NOW)
        assert [d["count"] for d in days] == [1, 0, 0, 0, 0, 1, 1, 1]


def test_directory_search_is_literal_and_legacy_lookup_stays_exact(panel):
    for q in [" @VERA_ ", "вЕр", "YP-AB0003", "7800000001", "3", "VERA@example.test"]:
        assert _ids(_page(panel, q=q)) == [3], q
    assert _ids(_page(panel, q="yp-ab000")) == [6, 4, 3, 2, 1]
    assert _ids(_page(panel, q="@vera")) == [3, 2]
    assert _ids(_page(panel, q="@vera", segment="onboarded", language="fr")) == [2]
    for q in ("%", "YP-%", "@", "x\x00y", "9" * 255, "@obsolete", "Гость", str(DEMO_ID_BASE + 1)):
        assert _page(panel, q=q) == {"total": 0, "users": [], "before": 0, "after": 0}, q
    with db.SessionLocal() as session:
        for q in ("@vera", "yp-ab000", "@obsolete", "%", "9" * 300, "@"):
            assert not admin_service.search_users(session, q)
        assert [u.id for u in admin_service.search_users(session, "@VERA_lab")] == [3]


def test_cursor_pagination_with_new_registration_between_requests(panel):
    with db.SessionLocal() as session:
        session.add_all(_user(n, 200000 + n, DAY, language="en", username=f"reader{n}")
                        for n in range(10, 36))
        session.commit()
    filters = {"q": "@reader", "language": "en"}
    first = _page(panel, **filters)
    assert first["after"] == 0 and first["total"] == 26 and len(first["users"]) == 12
    with db.SessionLocal() as session:
        session.add(_user(36, 200036, DAY, language="en", username="reader36"))
        session.commit()
    second = _page(panel, before=first["before"], **filters)
    last = _page(panel, before=second["before"], **filters)
    assert second["total"] == last["total"] == 27 and last["before"] == 0
    assert _ids(first) + _ids(second) + _ids(last) == list(range(35, 9, -1))
    assert _page(panel, after=last["after"], **filters) == second
    assert _ids(_page(panel, after=second["after"], **filters)) == _ids(first)


def test_invalid_directory_filters_are_rejected(panel):
    for body in ({"segment": "missing"}, {"language": "xx"}, {"after": 1, "before": 2}):
        assert panel.post(FEED, json=body, headers=_headers(1)).status_code == 400
    for body in ({"q": "x" * 256}, {"after": -1}, {"before": 2**31}):
        assert panel.post(FEED, json=body, headers=_headers(1)).status_code == 422
    for uid in (0, -1, 2**31, 2**64):
        assert panel.get(f"/api/admin/users/{uid}", headers=_headers(1)).status_code == 422


def test_directory_uses_only_count_and_one_projection_for_an_entire_page(panel):
    with db.SessionLocal() as session:
        access = admin_service.resolve_admin(session, 71001)
        statements = []

        @event.listens_for(session.connection(), "before_cursor_execute")
        def capture(conn, cursor, statement, params, context, many):
            statements.append(statement)

        page = admin_directory.directory(session, access, admin_directory.DirectoryIn())
        assert len(page["users"]) == 5
        assert len(statements) == 2
        assert all("password_hash" not in sql for sql in statements)
