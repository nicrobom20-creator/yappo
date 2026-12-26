import asyncio
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.content import MASCOTS
from app.models import User
from app.reminders import is_reminder_due, reminder_text

MSK = ZoneInfo("Europe/Moscow")


def _aware(year, month, day, hour, minute, zone="UTC"):
    return datetime(year, month, day, hour, minute, tzinfo=ZoneInfo(zone))


def test_reminder_is_due_only_after_local_time_without_study_or_duplicate():
    due_now = _aware(2026, 6, 1, 6, 0)  # 09:00 in Moscow
    assert is_reminder_due(
        reminder_time="09:00",
        timezone="Europe/Moscow",
        last_study_date=None,
        last_reminder_date=None,
        now=due_now,
    )
    early = _aware(2026, 6, 1, 5, 58)  # 08:58 in Moscow
    assert not is_reminder_due(
        reminder_time="09:00",
        timezone="Europe/Moscow",
        last_study_date=None,
        last_reminder_date=None,
        now=early,
    )
    local_day = due_now.astimezone(MSK).date()
    assert not is_reminder_due(
        reminder_time="09:00",
        timezone="Europe/Moscow",
        last_study_date=local_day,
        last_reminder_date=None,
        now=due_now,
    )
    assert not is_reminder_due(
        reminder_time="09:00",
        timezone="Europe/Moscow",
        last_study_date=None,
        last_reminder_date=local_day,
        now=due_now,
    )
    assert not is_reminder_due(
        reminder_time="",
        timezone="Europe/Moscow",
        last_study_date=None,
        last_reminder_date=None,
        now=due_now,
    )
    # Same UTC instant is morning in Vladivostok and night in Moscow.
    instant = _aware(2026, 6, 1, 0, 30)
    assert is_reminder_due(
        reminder_time="09:00",
        timezone="Asia/Vladivostok",
        last_study_date=None,
        last_reminder_date=None,
        now=instant,
    )
    assert not is_reminder_due(
        reminder_time="09:00",
        timezone="Europe/Moscow",
        last_study_date=None,
        last_reminder_date=None,
        now=instant,
    )


def test_reminder_uses_mascot_voice_and_goal():
    expected = {
        "parrot": "Яппо",
        "bunny": "Мими",
        "bear": "Бруно",
        "fox": "Рыжик",
        "cat": "Нора",
    }
    for mascot, name in expected.items():
        text = reminder_text(mascot, 20)
        assert name in text
        assert "20" in text
        assert mascot in MASCOTS


class _Bot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, reply_markup=None, parse_mode=None):
        assert parse_mode == "HTML"
        assert len(reply_markup.inline_keyboard) == len(reply_markup.inline_keyboard[0]) == 1
        self.sent.append((chat_id, text, reply_markup.inline_keyboard[0][0]))


def _user(session, telegram_id, **extra):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"r{telegram_id}",
        first_name="Аня",
        language="fr",
        mascot=extra.pop("mascot", "fox"),
        onboarded=True,
        timezone=extra.pop("timezone", "Europe/Moscow"),
        reminder_time=extra.pop("reminder_time", "09:00"),
        daily_goal=15,
        **extra,
    )
    session.add(user)
    session.commit()
    return user


def test_scheduler_sends_once_and_skips_studied_users(session):
    from app.bot import dispatch_reminders

    moment = datetime(2026, 6, 1, 6, 5, tzinfo=timezone.utc)  # 09:05 Moscow
    due = _user(session, 501, mascot="parrot")
    studied = _user(session, 502, mascot="bunny")
    studied.last_study_date = moment.astimezone(MSK).date()
    session.commit()
    bot = _Bot()
    first = asyncio.run(dispatch_reminders(bot, session, moment))
    assert first == [due.telegram_id]
    assert "Французский" in bot.sent[0][1]
    assert "Серия" not in bot.sent[0][1]
    assert bot.sent[0][2].text == "Начать практику"
    second = asyncio.run(dispatch_reminders(bot, session, moment))
    assert second == []
    assert len(bot.sent) == 1


def test_empty_study_time_falls_back_to_nineteen_and_can_be_turned_off(session):
    from app.bot import dispatch_reminders

    moment = datetime(2026, 6, 1, 16, 5, tzinfo=timezone.utc)  # 19:05 Moscow, after the fallback
    early = datetime(2026, 6, 1, 15, 40, tzinfo=timezone.utc)  # 18:40 Moscow
    user = _user(session, 503, reminder_time="", mascot="parrot")
    bot = _Bot()
    assert asyncio.run(dispatch_reminders(bot, session, early)) == []
    sent = asyncio.run(dispatch_reminders(bot, session, moment))
    assert sent == [user.telegram_id]
    assert "Французский" in bot.sent[0][1]
    user.reminders_on = False
    user.last_reminder_date = None
    session.commit()
    assert asyncio.run(dispatch_reminders(_Bot(), session, moment)) == []


def test_invitation_uses_real_daily_context_for_each_language():
    from html import unescape
    from types import SimpleNamespace
    from app.content import LANGUAGES
    from app.course_workshop import TOPICS
    from app.daily import daily_tasks
    from app.reminders import study_note

    for language, data in LANGUAGES.items():
        topics = set()
        for day in range(len(TOPICS)):
            today = date(2026, 12, 26) + timedelta(days=day)
            user = SimpleNamespace(language=language)
            note = study_note(user, today, evening=False, review=False)
            dialog = daily_tasks(language, today)[2]
            assert note.path == "/daily"
            assert data["name"] in note.html
            assert f"<blockquote>{dialog['context']}</blockquote>" in unescape(note.html)
            assert dialog["answer"] not in unescape(note.html)
            assert len(note.html) < 160
            assert not any(word in note.html for word in ("жалко", "пропадёт", "обидчивая", "Stars", "Premium"))
            topics.add(note.html)
        assert len(topics) == len(TOPICS)


def test_one_native_action_even_with_payments_enabled(session, monkeypatch):
    from app.bot import dispatch_reminders
    from app.config import get_settings
    from app.engagement import note_mistake

    base = "https://example.test/mini"
    monkeypatch.setattr(get_settings(), "webapp_url", base + "/")
    monkeypatch.setattr(get_settings(), "rollypay_api_key", "test-only")
    monkeypatch.setattr(get_settings(), "rollypay_test", False)
    assert get_settings().rollypay_enabled
    user = _user(session, 509, reminder_time="20:00", streak=5)
    note_mistake(session, user, "private phrase", "личная запись")
    bot = _Bot()
    moment = _aware(2026, 12, 26, 17, 0)
    assert asyncio.run(dispatch_reminders(bot, session, moment - timedelta(minutes=5))) == []
    assert asyncio.run(dispatch_reminders(bot, session, moment)) == [509]
    assert asyncio.run(dispatch_reminders(bot, session, moment + timedelta(hours=2))) == []
    assert len(bot.sent) == 1
    _, text, button = bot.sent[0]
    assert "private" not in text and "5 слов" not in text and "личная запись" not in text
    assert button.web_app.url == base + "/mistakes"
    assert button.text == "Открыть карточки" and button.callback_data is None
    assert user.mistake_ping == user.last_reminder_date == moment.date()
    assert asyncio.run(dispatch_reminders(bot, session, moment + timedelta(days=1))) == [509]
    assert bot.sent[-1][2].web_app.url == base + "/daily"
    assert bot.sent[-1][2].model_dump(exclude_none=True)["style"] == "primary"


def test_legacy_notices_and_completed_lessons_also_suppress_review(session):
    from app.bot import dispatch_reminders
    from app.engagement import note_mistake

    moment = _aware(2026, 12, 26, 18, 30)
    for i, marker in enumerate(("streak_ping_date", "mistake_ping", "last_study_date")):
        user = _user(session, 610 + i, **{marker: moment.date()})
        note_mistake(session, user, "Please", "Пожалуйста")
    assert asyncio.run(dispatch_reminders(_Bot(), session, moment)) == []


def test_overlapping_sender_cannot_duplicate_message_on_timeout(session):
    from app import db
    from app.bot import dispatch_reminders

    moment = _aware(2026, 12, 26, 17, 0)
    user = _user(session, 622)

    class UncertainBot(_Bot):
        async def send_message(self, *args, **kwargs):
            await super().send_message(*args, **kwargs)
            raise TimeoutError()

    bot = UncertainBot()
    with db.SessionLocal() as other:
        stale = other.get(User, user.id)
        other.commit()
        assert asyncio.run(dispatch_reminders(bot, session, moment)) == []
        # The second worker already read yesterday's state before the reservation.
        assert stale.last_reminder_date is None
        assert asyncio.run(dispatch_reminders(bot, other, moment)) == []
    assert asyncio.run(dispatch_reminders(bot, session, moment)) == []
    assert user.last_reminder_date == moment.date()
    assert len(bot.sent) == 1


def test_rate_limit_retry_keeps_the_same_action(session, monkeypatch):
    from aiogram.exceptions import TelegramRetryAfter
    from aiogram.methods import SendMessage
    from app.bot import dispatch_reminders
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "webapp_url", "https://example.test/")
    _user(session, 623)

    class Limited(_Bot):
        async def send_message(self, *args, **kwargs):
            await super().send_message(*args, **kwargs)
            if len(self.sent) == 1:
                raise TelegramRetryAfter(method=SendMessage(chat_id=623, text="retry"),
                                         message="limited", retry_after=0)

    bot = Limited()
    assert asyncio.run(dispatch_reminders(bot, session, _aware(2026, 12, 26, 17, 0))) == [623]
    assert len(bot.sent) == 2 and bot.sent[0] == bot.sent[1]
    assert bot.sent[1][2].web_app.url == "https://example.test/daily"


def test_rate_limit_respects_opt_out_before_retry(session):
    from aiogram.exceptions import TelegramRetryAfter
    from aiogram.methods import SendMessage
    from app import db
    from app.bot import dispatch_reminders

    user = _user(session, 624)

    class OptOut(_Bot):
        async def send_message(self, *args, **kwargs):
            await super().send_message(*args, **kwargs)
            with db.SessionLocal() as other:
                other.get(User, user.id).reminders_on = False
                other.commit()
            raise TelegramRetryAfter(method=SendMessage(chat_id=624, text="retry"),
                                     message="limited", retry_after=0)

    bot = OptOut()
    assert asyncio.run(dispatch_reminders(bot, session, _aware(2026, 12, 26, 17, 0))) == []
    assert len(bot.sent) == 1
