"""Tests for main bot /start, fallback text, and dynamic SessionLocal resolution."""

import asyncio
from types import SimpleNamespace

from aiogram.filters import CommandObject

from app import bot, db


class _FakeMessage:
    def __init__(self, text: str, user_id: int = 777001, username: str = "tester", first_name: str = "Тест"):
        self.text = text
        self.from_user = SimpleNamespace(id=user_id, username=username, first_name=first_name)
        self.chat = SimpleNamespace(id=user_id)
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
    assert any("Как всё устроено" in b for b in buttons)

    plain_msg = _FakeMessage("привет, как начать?")
    asyncio.run(bot.on_fallback_text(plain_msg))
    assert len(plain_msg.replies) == 1
    fallback_reply, fallback_kb = plain_msg.replies[0]
    assert fallback_reply == bot.FALLBACK_TEXT
    assert fallback_kb is not None
    fb_buttons = [btn.text for row in fallback_kb.inline_keyboard for btn in row]
    assert any("Как всё устроено" in b for b in fb_buttons)


def test_init_db_idempotent(client):
    """Running init_db() repeatedly on an already-migrated DB succeeds cleanly."""
    db.init_db()
    db.init_db()
