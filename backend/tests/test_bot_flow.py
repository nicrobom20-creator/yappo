"""Tests for main bot /start, fallback text, and dynamic SessionLocal resolution."""

import asyncio
from types import SimpleNamespace

from aiogram.filters import CommandObject

from app import bot, db


class _FakeMessage:
    def __init__(self, text: str, user_id: int = 777001, username: str = "tester", first_name: str = "Тест"):
        self.text = text
        self.from_user = SimpleNamespace(id=user_id, username=username, first_name=first_name)
        self.chat = SimpleNamespace(id=user_id, type="private")
        self.replies: list[tuple[str, object]] = []

    async def answer(self, text: str, reply_markup=None, **kwargs):
        self.replies.append((text, reply_markup))


def test_bot_session_uses_live_database_sessionlocal(client):
    """bot._session() must resolve db.SessionLocal dynamically even after reset_engine()."""
    db.reset_engine()
    db.init_db()
    session = bot._session()
    try:
        assert session is not None
    finally:
        session.close()


def test_cmd_start_and_fallback_text_reply(client):
    """/start sends welcome + start_keyboard, and plain text after /start gets a helpful reply."""
    start_msg = _FakeMessage("/start")
    asyncio.run(bot.cmd_start(start_msg, CommandObject(prefix="/", command="start", args="")))
    assert len(start_msg.replies) == 1
    welcome, start_kb = start_msg.replies[0]
    assert "Привет, Тест" in welcome
    assert start_kb is not None
    buttons = [btn.text for row in start_kb.inline_keyboard for btn in row]
    assert buttons == ["Открыть Yappo"]
    assert "For here or to go?" in welcome and "To go, please." in welcome

    plain_msg = _FakeMessage("привет, как начать?")
    asyncio.run(bot.on_fallback_text(plain_msg))
    assert len(plain_msg.replies) == 1
    fallback_reply, fallback_kb = plain_msg.replies[0]
    assert fallback_reply == bot.FALLBACK_TEXT
    assert fallback_kb is not None
    fb_buttons = [btn.text for row in fallback_kb.inline_keyboard for btn in row]
    assert fb_buttons == ["Открыть Yappo"]
    assert "/how" in fallback_reply


def test_init_db_idempotent(client):
    """Running init_db() repeatedly on an already-migrated DB succeeds cleanly."""
    db.init_db()
    db.init_db()


def test_info_commands_keep_direct_links_without_checkout_rows(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "public_base_url", "https://example.test")
    monkeypatch.setattr(get_settings(), "webapp_url", "https://example.test")
    for command, handler, link in [
        ("privacy", bot.cmd_privacy, "https://example.test/privacy"),
        ("terms", bot.cmd_terms, "https://example.test/terms"),
        ("support", bot.cmd_support, bot.SUPPORT_URL),
        ("paysupport", bot.cmd_paysupport, bot.SUPPORT_URL),
        ("help", bot.cmd_help, "https://example.test"),
    ]:
        message = _FakeMessage("/" + command)
        asyncio.run(handler(message))
        text, keyboard = message.replies[0]
        assert len(keyboard.inline_keyboard) == len(keyboard.inline_keyboard[0]) == 1
        btn = keyboard.inline_keyboard[0][0]
        assert btn.callback_data is None
        assert (btn.web_app.url if btn.web_app else btn.url) == link
        if command == "help":
            assert all(f"/{cmd}" in text for cmd in ("premium", "terms", "pricing", "privacy", "support"))


def test_slow_profile_lookup_does_not_hold_start(monkeypatch):
    from threading import Event

    release = Event()

    def sleeping_profile(*_args):
        release.wait(timeout=5)
        return bot._start_note(None)

    async def run():
        monkeypatch.setattr(bot, "_load_start_note", sleeping_profile)
        message = _FakeMessage("/start")
        try:
            await asyncio.wait_for(bot.cmd_start(message, CommandObject(command="start")), timeout=2.5)
            assert len(message.replies) == 1
            assert "For here or to go?" in message.replies[0][0]
        finally:
            release.set()

    asyncio.run(run())
