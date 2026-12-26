import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.bot import dispatch_reminders
from app.engagement import (
    buy_shield,
    claim_gift,
    feed_pet,
    in_rescue_window,
    note_mistake,
    pet_view,
    subscription_view,
)
from app.models import Payment, User
from app.payments import apply_payment_event
from app.reminders import local_today
from app.services import ServiceError, _apply_profile, get_or_create_user, voice_turn


def _user(session, telegram_id=9100, **extra):
    user, _ = get_or_create_user(session, telegram_id, "eng", "Мира", "")
    user.language = "en"
    user.mascot = "parrot"
    user.onboarded = True
    user.timezone = "Europe/Moscow"
    for key, value in extra.items():
        setattr(user, key, value)
    session.commit()
    return user


def test_pet_grows_misses_a_day_and_eats_a_cracker(session):
    user = _user(session)
    today = local_today("Europe/Moscow", datetime.now(timezone.utc))
    user.pet_since = today - timedelta(days=9)
    user.last_study_date = today - timedelta(days=3)
    user.crackers = 1
    session.commit()
    view = pet_view(user, today)
    assert view["code"] == "teen"
    assert view["missed"] is True
    assert view["line"] == "Рад тебя видеть! Заглянем на карту?"
    fed = feed_pet(user, today)
    assert fed["crackers"] == 0
    assert fed["full"] > view["full"]
    with pytest.raises(ServiceError):
        feed_pet(user, today)


def test_shield_spends_coins_and_premium_gets_two_free(session):
    user = _user(session, 9101, streak=4, coins=30)
    yesterday = local_today("Europe/Moscow", datetime.now(timezone.utc)) - timedelta(days=1)
    user.last_study_date = yesterday
    session.commit()
    bought = buy_shield(session, user)
    assert bought["paid"] == 30
    assert user.coins == 0
    assert user.shield_on == local_today("Europe/Moscow", datetime.now(timezone.utc))

    premium = _user(session, 9102, streak=6, coins=0, premium_until=datetime.utcnow() + timedelta(days=10))
    premium.last_study_date = yesterday
    session.commit()
    assert buy_shield(session, premium)["paid"] == 0
    premium.shield_on = None
    premium.last_study_date = yesterday
    session.commit()
    assert buy_shield(session, premium)["paid"] == 0
    premium.shield_on = None
    premium.last_study_date = yesterday
    session.commit()
    with pytest.raises(ServiceError):
        buy_shield(session, premium)


def test_rescue_window_is_the_last_hours(session):
    user = _user(session, 9103, streak=3)
    user.last_study_date = datetime(2026, 12, 13).date()
    late = datetime(2026, 12, 14, 18, 30, tzinfo=timezone.utc)  # 21:30 Moscow
    early = datetime(2026, 12, 14, 16, 30, tzinfo=timezone.utc)  # 19:30 Moscow
    assert in_rescue_window(user, late) is True
    assert in_rescue_window(user, early) is False


def test_subscription_status_stays_available_without_user_cancel(client):
    from app import engagement

    assert not hasattr(engagement, "cancel_autorenew")
    auth = client.post("/api/auth/demo", json={"device_id": "sub-status"})
    assert auth.status_code == 200
    headers = {"Authorization": "Bearer " + auth.json()["token"]}
    status = client.get("/api/subscription", headers=headers)
    assert status.status_code == 200
    body = status.json()
    assert body["month_rub"] == 199
    assert body["year_rub"] == 1999
    assert "active" in body
    assert "until_label" in body
    cancel = client.post("/api/subscription/cancel", headers=headers)
    assert cancel.status_code in {404, 405}


def test_user_facing_copy_does_not_offer_subscription_cancel():
    import inspect

    from app.bot import PAYSUPPORT_TEXT, cmd_help, cmd_subscription, terms_text

    banned = ("отмен", "остановить", "My Stars", "Мои Stars")
    texts = [
        terms_text(),
        PAYSUPPORT_TEXT,
        inspect.getsource(cmd_help),
        inspect.getsource(cmd_subscription),
    ]
    for text in texts:
        lowered = text.lower()
        for phrase in banned:
            assert phrase.lower() not in lowered, phrase


def test_gift_does_not_grant_the_buyer_until_a_friend_claims(session):
    buyer = _user(session, 9105)
    friend = _user(session, 9106)
    session.add(Payment(
        user_id=buyer.id,
        order_id="yp_gift_1",
        plan="gift",
        amount="199.00",
        currency="RUB",
        status="pending",
        method="rollypay",
        days=30,
        gift_code="abcd1234",
        is_test=True,
    ))
    session.commit()
    result = apply_payment_event(session, {
        "event_type": "payment.paid",
        "order_id": "yp_gift_1",
        "amount": "199.00",
        "currency": "RUB",
        "test": True,
        "payment_id": "pay_g",
    })
    session.commit()
    assert result == "ok"
    session.refresh(buyer)
    assert buyer.premium_until is None
    with pytest.raises(ServiceError):
        claim_gift(session, buyer, "abcd1234")
    claimed = claim_gift(session, friend, "abcd1234")
    assert claimed["user"]["premium"] is True
    with pytest.raises(ServiceError):
        claim_gift(session, _user(session, 9107), "abcd1234")


def test_voice_is_unlimited_for_premium_and_scenes_exist(session):
    user = _user(session, 9108, premium_until=datetime.utcnow() + timedelta(days=2))
    from app.models import UsageDay

    row = UsageDay(user_id=user.id, day=local_today(user.timezone, datetime.now(timezone.utc)), call_seconds=500)
    session.add(row)
    session.commit()
    spoken = asyncio.run(voice_turn(session, user, scene="passport", text="Here is my passport", history=[]))
    assert spoken["call_limit"] is None
    assert spoken["reply"]


def test_consent_and_age_are_stored(session):
    user = _user(session, 9109, onboarded=False, language="", mascot="")
    _apply_profile(user, {
        "language": "en",
        "mascot": "parrot",
        "daily_goal": 15,
        "timezone": "Europe/Moscow",
        "age_band": "under14",
        "consent_terms": True,
        "consent_voice": True,
        "reminders": False,
    }, require=True)
    session.commit()
    assert user.age_band == "under14"
    assert user.kids_mode is True
    assert user.consent_terms_at is not None
    assert user.consent_voice_at is not None
    assert user.reminders_on is False
    assert user.onboarded is True


def test_care_messages_respect_reminders_off(session):
    class Bot:
        def __init__(self):
            self.sent = []

        async def send_message(self, chat_id, text, reply_markup=None, parse_mode=None):
            assert parse_mode == "HTML"
            assert len(reply_markup.inline_keyboard) == len(reply_markup.inline_keyboard[0]) == 1
            self.sent.append((chat_id, text, reply_markup.inline_keyboard[0][0]))

    moment = datetime(2026, 12, 14, 18, 30, tzinfo=timezone.utc)  # 21:30 Moscow
    quiet = _user(session, 9110, streak=5, reminders_on=False)
    quiet.last_study_date = datetime(2026, 12, 13).date()
    loud = _user(session, 9111, streak=5, reminders_on=True)
    loud.last_study_date = datetime(2026, 12, 13).date()
    session.commit()
    note_mistake(session, loud, "I'd like a tea", "мне чай")
    bot = Bot()
    sent = asyncio.run(dispatch_reminders(bot, session, moment))
    assert quiet.telegram_id not in sent
    assert sent == [loud.telegram_id]
    assert len(bot.sent) == 1
    _, text, button = bot.sent[0]
    assert "Два диалога" in text and "оборв" not in text
    assert (button.web_app.url if button.web_app else button.url).endswith("/rescue")
    assert loud.streak_ping_date == loud.last_reminder_date == moment.date()
    assert loud.mistake_ping is None
    assert asyncio.run(dispatch_reminders(bot, session, moment)) == []


def test_subscription_labels_use_real_prices(session):
    user = _user(session, 9112, premium_until=datetime(2027, 1, 14), autorenew=True)
    view = subscription_view(session, user)
    assert "199" in view["price"]
    assert view["year_rub"] == 1999
    assert view["until_label"].startswith("14 января")


def test_concurrent_gift_claims_only_grant_once(session):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from app import db

    buyer = _user(session, 9650)
    recipients = [_user(session, n).id for n in (9651, 9652)]
    gift = Payment(user_id=buyer.id, order_id="one_gift", plan="gift", amount="199.00",
                   days=30, gift_code="onecode", status="paid", premium_applied=True)
    session.add(gift)
    session.commit()
    start = Barrier(2, timeout=10)
    moment = datetime(2026, 6, 1)

    def claim(uid):
        with db.SessionLocal() as other:
            account = other.get(User, uid)
            start.wait()
            try:
                claim_gift(other, account, "onecode", now=moment)
            except ServiceError as exc:
                return exc.status
            return 200

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(claim, recipients)) == [200, 409]
    session.expire_all()
    assert gift.gift_claimed_by in recipients
    for uid in recipients:
        expected = moment + timedelta(days=30) if gift.gift_claimed_by == uid else None
        assert session.get(User, uid).premium_until == expected
