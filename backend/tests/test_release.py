from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.admin_service import Access, grant_premium, delete_user
from app.analytics import learning_metrics, revenue
from app.content import LANGUAGES, scene_script
from app.duels import create_duel, join_duel, questions, rounds, shadow_duel
from app.models import AuditEntry, Payment, Progress, User, XpEvent
from app.ranking import weekly_board
from app.services import ServiceError, quests_payload, lesson_payload
from app.words import save_word, grade_word

NOW = datetime(2026, 5, 15, 12)


def pupil(session, uid, **kwargs):
    user = User(telegram_id=uid, referral_code=f"R{uid}", public_id=f"YP-{uid}", **kwargs)
    session.add(user)
    session.flush()
    return user


def test_revenue_and_access(session):
    user = pupil(session, 101)
    owner = Access(900, "owner", True)
    with pytest.raises(ServiceError) as error:
        grant_premium(session, user, 15, Access(901, "admin", True))
    assert error.value.status == 403
    grant_premium(session, user, 15, owner)
    session.commit()
    assert session.scalar(select(AuditEntry)).action == "premium.grant"
    for i, (currency, amount, status, test) in enumerate([
        ("RUB", "199.00", "paid", False), ("XTR", "150", "paid", False),
        ("XTR", "130", "refunded", False), ("RUB", "123", "paid", True),
        ("RUB", "NaN", "paid", False),
    ]):
        session.add(Payment(user_id=user.id, order_id=str(i), plan="month", currency=currency,
                            status=status, amount=amount, is_test=test))
    session.commit()
    assert revenue(session) == {"revenue_rub": 199.0, "stars_received": 150, "invalid_payments": 1}
    with pytest.raises(ServiceError):
        delete_user(session, owner, user.id)
    assert session.get(User, user.id)


def test_cohorts_and_return_days(session):
    u = pupil(session, 111, created_at=NOW-timedelta(days=2), last_study_at=NOW-timedelta(hours=15))
    pupil(session, 112, created_at=NOW-timedelta(days=2))
    pupil(session, 113, created_at=NOW-timedelta(days=10), last_study_at=NOW-timedelta(days=4))
    for lesson in ("zh-1-vocab", "zh-1-choice"):
        session.add(Progress(user_id=u.id, node_id=lesson, xp=25, completed_at=NOW-timedelta(hours=15)))
    session.commit()
    m = learning_metrics(session, NOW)
    assert [m[key] for key in ("dau", "wau", "mau", "completed_lessons")] == [1, 2, 2, 2]
    assert m["first_lesson_percent"] == 33.3
    assert m["retention"]["d1"] == {"cohort": 2, "returned": 1, "percent": 50.0}
    assert m["retention"]["d7"]["percent"] is None


def test_board_includes_real_position_and_hides_non_public_profiles(session):
    me = pupil(session, 199)
    for i in range(25):
        u = pupil(session, i+1, xp=100-i, age_band="teen" if i == 22 else "adult",
                  private_profile=i == 23, kids_mode=i == 24)
        session.add(XpEvent(user_id=u.id, amount=i+1, reason="lesson", created_at=NOW))
    session.commit()
    rows = weekly_board(session, me, NOW)
    assert len(rows) == 21 and rows[-1]["rank"] == 23 and rows[-1]["you"]
    assert rows[0]["weekly_xp"] == 22 and rows[0]["id"] == "place-1"


def test_recommendations_and_optional_workshop(session):
    u = pupil(session, 109, language="it", onboarded=True)
    for node in ("it-1-story", "it-1-vocab"):
        session.add(Progress(user_id=u.id, node_id=node, xp=20, mistakes=1))
    card = save_word(session, u, "Grazie", "Спасибо")
    session.commit()
    data = quests_payload(session, u)
    assert [item["url"] for item in data["plan"]] == ["/words", "/trial/it-1-vocab", "/trial/it-1-choice"]
    assert next(ch for ch in data["story"] if ch["id"] == "it-workshop")["unlocked"]
    assert lesson_payload(session, u, "it-1-vocab")["replay"]
    grade_word(session, u, card["id"], True)
    session.commit()
    assert quests_payload(session, u)["plan"][0]["url"] == "/trial/it-1-vocab"
    save_word(session, u, "Grazie", "Спасибо", missed=True)
    assert quests_payload(session, u)["plan"][0]["url"] == "/words"


def test_voice_is_optional_and_revocable(client):
    assert client.get("/ready").is_success
    response = client.post("/api/auth/demo", json={"device_id": "consent-test"})
    assert response.headers["cache-control"] == "no-store"
    client.headers["Authorization"] = "Bearer " + response.json()["token"]
    data = dict(language="zh", mascot="parrot", daily_goal=10, timezone="UTC", consent_voice=False,
                age_band="teen", consent_terms=True)
    assert client.post("/api/onboarding", json=data).is_success
    assert client.patch("/api/settings", json=dict(age_band="adult")).status_code == 400
    for allowed in (True, False):
        assert client.patch("/api/settings", json={"consent_voice": allowed}).json()["consent_voice"] == allowed
    assert client.post("/api/speech", files={"audio": ("audio.webm", b"test")}).status_code == 403


def test_six_localized_duels_and_one_daily_reward(session):
    for i, lang in enumerate(LANGUAGES):
        u = pupil(session, 300+i, language=lang)
        public = questions(lang)
        answers = {q["id"]: q["answer"] for q in rounds(lang)}
        assert len(public) == len(answers) == 5
        assert all("answer" not in q and answers[q["id"]] in q["options"] for q in public)
        assert all(scene_script(lang, key) for key in ("hotel", "restaurant", "passport"))
        assert shadow_duel(session, u, answers)["prize"] == 15
        assert shadow_duel(session, u, answers)["prize"] == 0
    row = create_duel(session, u)
    with pytest.raises(ServiceError):
        join_duel(session, pupil(session, 500, language="zh"), row.code)


def test_partner_review_is_logged_once(session):
    from app.models import Partner, PartnerLink
    from app.partners import review_partner
    partner = Partner(user_id=pupil(session, 711).id, channel="language")
    session.add(partner)
    session.commit()
    for _ in range(2):
        review_partner(session, partner.id, approve=True, actor=103)
    assert session.scalars(select(PartnerLink)).one().partner_id == partner.id
    action = session.scalars(select(AuditEntry)).one()
    assert action.actor == 103 and action.action == "partner.active"
    with pytest.raises(ServiceError):
        review_partner(session, partner.id, approve=False, actor=103)


def test_too_long_utf8_password_reported_as_input_error(client):
    response = client.post("/api/auth/register", json={"email": "qa@example.org", "password": "я"*40})
    assert response.status_code == 400


def test_concurrent_chat_cannot_exceed_quota(client):
    from concurrent.futures import ThreadPoolExecutor
    response = client.post("/api/auth/demo", json={"device_id": "chat-test"})
    client.headers["Authorization"] = "Bearer " + response.json()["token"]
    assert client.post("/api/onboarding", json=dict(language="zh", mascot="parrot", daily_goal=10,
        timezone="UTC", age_band="teen", consent_terms=True)).is_success
    assert client.post("/api/chat", json={"scene":"cafe","focus":"unknown"}).status_code == 422

    def send(_):
        return client.post("/api/chat", json={"scene":"cafe","text":"你好", "focus":"words"}).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(send, range(7))) == [200]*5 + [429]*2
    assert client.get("/api/me").json()["usage"]["chat"] == 5


def test_profile_render_does_not_modify_pet_or_create_usage(session):
    from app.models import UsageDay
    from app.services import serialize_user

    u = pupil(session, 801, language="en")
    session.commit()
    assert serialize_user(session, u)["home"]["pet"]["days"] == 0
    assert u.pet_tick is None and u.pet_since is None
    assert session.scalar(select(UsageDay)) is None
    assert not session.dirty and not session.new


def test_campaign_funnel_first_start_only(session):
    from app.services import get_or_create_user
    student, joined = get_or_create_user(session, 9871, start_param="ad_studio")
    assert not joined and not student.referred_by_id
    student.onboarded = True
    for node in ("zh-1-vocab", "zh-1-choice"):
        session.add(Progress(user_id=student.id, node_id=node))
    session.commit()
    get_or_create_user(session, 9871, start_param="ad_story")
    get_or_create_user(session, 9872, start_param="ad_studio")
    get_or_create_user(session, -9873, start_param="ad_studio")
    other, _ = get_or_create_user(session, 9874, start_param="ad_arbitrary")
    session.commit()
    assert not other.acquisition_source
    assert learning_metrics(session, NOW)["campaigns"] == [
        dict(source="ad_studio", label="Сайт студии", registered=2, onboarded=1, learned=1)]


def test_release_status_requires_verified_webhook(client, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app import main, bot
    settings = SimpleNamespace(public_base_url="https://example.test", webapp_url="https://example.test",
                               bot_mode="webhook", app_secret="test-secret", bot_username="@YappoLang_Bot")
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    fake = AsyncMock()
    fake.me.return_value = SimpleNamespace(username="yappolang_bot")
    fake.get_webhook_info.return_value = SimpleNamespace(url="https://example.test/webhooks/telegram",
                                                        allowed_updates=None)
    fake.set_my_commands.side_effect = RuntimeError("menu unavailable")
    monkeypatch.setattr(bot, "get_bot", lambda: fake)
    monkeypatch.setenv("RENDER_GIT_COMMIT", "a" * 40)
    assert not client.get("/ready").json()["webhook_verified"]
    asyncio.run(main._configure_bot(client.app))
    fake.set_webhook.assert_awaited_once()
    args = fake.set_webhook.await_args.kwargs
    assert set(args["allowed_updates"]) >= {"message", "callback_query", "pre_checkout_query"}
    assert args["drop_pending_updates"] is False
    assert client.get("/ready").json() == {
        "ok": True, "release": "a" * 12, "webhook_verified": True,
        "admin_webhook_verified": False, "partner_email_verification_required": False,
    }

    fake.get_webhook_info.return_value.allowed_updates = ["callback_query", "pre_checkout_query"]
    monkeypatch.setattr(main.asyncio, "sleep", AsyncMock())
    asyncio.run(main._configure_bot(client.app))
    assert not client.get("/ready").json()["webhook_verified"]

    fake.set_webhook.reset_mock()
    fake.me.return_value = SimpleNamespace(username="another_bot")
    asyncio.run(main._configure_bot(client.app))
    fake.set_webhook.assert_not_awaited()
    assert not client.get("/ready").json()["webhook_verified"]
