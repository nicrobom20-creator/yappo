"""Deliver Telegram-shaped updates through FastAPI and aiogram without network I/O."""

from datetime import date
from html import unescape
from itertools import count

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import GetMe, SendMessage
from aiogram.types import User

from app import bot, db
from app.config import get_settings
from app.daily import daily_tasks
from app.models import User as Learner
from app.security import telegram_webhook_token

APP_URL = "https://school.example"
BOT_NAME = "YappoLang_Bot"


@pytest.fixture
def deliver(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "bot_token", "123456:local-test-only")
    monkeypatch.setattr(settings, "webapp_url", APP_URL + "/")
    monkeypatch.setattr(settings, "bot_username", BOT_NAME)
    headers = {"X-Telegram-Bot-Api-Secret-Token": telegram_webhook_token(settings.app_secret, "bot")}
    sequence = count(1)
    calls = []

    class LocalBot(Bot):
        reject_markup = False

        async def __call__(self, method, **kwargs):
            if isinstance(method, GetMe):
                return User(id=self.id, is_bot=True, first_name="Yappo", username=BOT_NAME)
            calls.append(method)
            assert isinstance(method, SendMessage), type(method).__name__
            if self.reject_markup and method.reply_markup is not None:
                raise TelegramBadRequest(method=method, message="Bad Request: BUTTON_TYPE_INVALID")
            return True

    local = LocalBot(settings.bot_token)
    monkeypatch.setattr(bot, "_bot", local)

    def post(*, group=False, reject_markup=False, first_name="Аня", **content):
        calls.clear()
        local.reject_markup = reject_markup
        number = next(sequence)
        sender = {"id": 7611, "is_bot": False, "first_name": first_name, "username": "private_learner"}
        chat = {"id": -123, "type": "group"} if group else {"id": sender["id"], "type": "private"}
        message = {"message_id": number, "date": 1700000000, "from": sender, "chat": chat, **content}
        response = client.post("/webhooks/telegram", headers=headers, json={"update_id": number, "message": message})
        assert response.is_success
        assert all(isinstance(call, SendMessage) and call.chat_id == chat["id"] for call in calls)
        return list(calls)

    return post


def _one_app_button(reply):
    [[button]] = reply.reply_markup.inline_keyboard
    assert button.web_app is not None
    return button.web_app.url


def test_private_start_including_repeat_and_explicit_bot_name(deliver):
    for command in ("/start", "/start", f"/start@{BOT_NAME}"):
        reply, = deliver(text=command)
        assert "Привет" in reply.text
        assert "For here or to go?" in reply.text and "To go, please." in reply.text
        assert not any(term in reply.text.lower() for term in ("premium", "stars", "тариф", "оплат"))
        assert _one_app_button(reply).startswith(APP_URL + "/")


def test_returning_learner_sees_their_daily_dialogue(deliver, monkeypatch):
    today = date(2026, 12, 26)
    monkeypatch.setattr(bot, "local_today", lambda zone, moment: today)
    deliver(text="/start")
    with db.SessionLocal() as session:
        learner = session.query(Learner).filter_by(telegram_id=7611).one()
        learner.onboarded = True
        learner.language = "fr"
        session.commit()

    reply, = deliver(text="/start")
    assert _one_app_button(reply) == APP_URL + "/daily"
    assert "Французский" in reply.text
    assert daily_tasks("fr", today)[2]["context"] in unescape(reply.text)
    assert "For here or to go?" not in reply.text


def test_start_escapes_telegram_display_name(deliver):
    reply, = deliver(text="/start", first_name="Аня <A> & Б")
    assert reply.parse_mode == "HTML"
    assert "Аня &lt;A&gt; &amp; Б" in reply.text
    assert "<A>" not in reply.text


def test_start_can_still_welcome_if_profile_unavailable(deliver, monkeypatch):
    def offline(*args, **kwargs):
        raise RuntimeError("local database unavailable")

    monkeypatch.setattr(bot, "get_or_create_user", offline)
    reply, = deliver(text="/start")
    assert "For here or to go?" in reply.text and "database" not in reply.text
    assert _one_app_button(reply).rstrip("/") == APP_URL


def test_private_text_opens_app(deliver):
    reply, = deliver(text="Как начать заниматься?")
    assert reply.text.strip()
    assert _one_app_button(reply).startswith(APP_URL + "/")


def test_group_start_links_to_private_bot_without_exposing_profile(deliver):
    reply, = deliver(group=True, text="/start")
    [[button]] = reply.reply_markup.inline_keyboard
    assert button.url == f"https://t.me/{BOT_NAME}"
    assert button.web_app is None
    assert "private_learner" not in reply.text and "Аня" not in reply.text


@pytest.mark.parametrize("kind", ["voice", "audio"])
def test_private_recording_gets_chat_link_without_downloading_audio(deliver, kind):
    media = {"file_id": "local-file", "file_unique_id": "local-id", "duration": 3}
    reply, = deliver(**{kind: media})
    assert _one_app_button(reply) == APP_URL + "/chat"


def test_start_retries_with_plain_text_if_telegram_rejects_keyboard(deliver):
    first, fallback = deliver(text="/start", reject_markup=True, first_name="Аня & Б")
    assert first.reply_markup is not None
    assert fallback.reply_markup is None
    assert fallback.parse_mode is None
    assert "Аня & Б" in fallback.text and "For here or to go?" in fallback.text
    assert "<b>" not in fallback.text and "<blockquote>" not in fallback.text
