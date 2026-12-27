"""Telegram return journeys using the local webhook transport, without network calls."""
from datetime import datetime, timedelta

import pytest

from app import bot, db
from app.clock import naive_utc
from app.daily import daily_tasks, finish_daily
from app.models import DailyPractice, Payment, User
from test_learner_webhook import APP_URL, _one_app_button, deliver


@pytest.mark.parametrize("premium", [False, True])
def test_passed_practice_returns_to_map_only_for_current_language_and_local_day(deliver, monkeypatch, premium):
    moment = datetime(2026, 6, 12, 22)
    today = bot.local_today("Europe/Moscow", moment)
    monkeypatch.setattr(bot, "local_today", lambda zone, now: today)
    deliver(text="/start")
    with db.SessionLocal() as session:
        user = session.query(User).filter_by(telegram_id=7611).one()
        user.onboarded, user.language, user.mascot = True, "en", "parrot"
        if premium:
            user.premium_until = naive_utc() + timedelta(days=30)
        session.commit()
        answers = {task["id"]: task["answer"] for task in daily_tasks("en", today)}
        finish_daily(session, user, answers, moment)

    for command in ("/start", "/start@YappoLang_Bot"):
        reply, = deliver(text=command)
        assert _one_app_button(reply).rstrip("/") == APP_URL
        assert "Практика дня пройдена" in reply.text
        assert reply.reply_markup.inline_keyboard[0][0].text == "Продолжить обучение"

    with db.SessionLocal() as session:
        user = session.query(User).filter_by(telegram_id=7611).one()
        user.language = "fr"
        session.add(DailyPractice(user_id=user.id, language="fr", day=today, passed=False,
                                  first_result="0100", tasks="[]"))
        session.commit()
    retry, = deliver(text="/start")
    assert _one_app_button(retry) == APP_URL + "/daily"
    with db.SessionLocal() as session:
        session.query(User).filter_by(telegram_id=7611).one().language = "en"
        session.commit()
    today += timedelta(days=1)
    tomorrow, = deliver(text="/start")
    assert _one_app_button(tomorrow) == APP_URL + "/daily"


@pytest.mark.parametrize("status, days, active", [
    ("paid", 20, True), ("paid", -1, False), ("failed", 20, False), (None, None, False),
])
def test_checkout_return_needs_confirmed_payment_and_active_access(deliver, status, days, active):
    deliver(text="/start")
    with db.SessionLocal() as session:
        user = session.query(User).filter_by(telegram_id=7611).one()
        if days is not None:
            user.premium_until = naive_utc() + timedelta(days=days)
        if status:
            session.add(Payment(user_id=user.id, order_id="local", amount="199.00", plan="month",
                                days=30, method="rollypay", status=status))
        session.commit()

    reply, = deliver(text="/start paid")
    assert ("Premium активен до" in reply.text) is active
    assert _one_app_button(reply).rstrip("/") == (APP_URL if active else APP_URL + "/premium")
    assert "Продлить" not in reply.reply_markup.inline_keyboard[0][0].text
    offer, = deliver(text="/premium")
    choices = [button.callback_data for row in offer.reply_markup.inline_keyboard for button in row]
    assert "stars:month" in choices and "stars:year" in choices
