import asyncio

import pytest

from sqlalchemy import select

from app.models import UsageDay
from app.phrase_bank import BANK
from app.services import ServiceError, get_or_create_user, voice_turn


def test_lesson_lines_are_real_phrases():
    for language, rows in BANK.items():
        assert len(rows) >= 20, language
        seen = set()
        for row in rows:
            assert " — " not in row["say"], row["say"]
            assert row["say"] not in seen, row["say"]
            seen.add(row["say"])
            assert row["ru"]


def _learner(session, telegram_id=880):
    user, _ = get_or_create_user(session, telegram_id, "call", "Аня", "")
    user.language = "en"
    user.mascot = "parrot"
    user.onboarded = True
    session.commit()
    return user


def test_voice_turn_answers_without_a_model_and_counts_seconds(session):
    user = _learner(session)
    first = asyncio.run(voice_turn(session, user, scene="cafe", text="", history=[]))
    assert first["reply"]
    assert first["call_seconds"] == 0
    assert first["call_limit"] == 180
    spoken = asyncio.run(voice_turn(session, user, scene="cafe", text="A tea, please", history=[]))
    assert spoken["reply"]
    assert spoken["call_seconds"] == 12
    again = asyncio.run(voice_turn(session, user, scene="cafe", text="No, thank you", history=[{"role": "user", "text": "A tea, please"}]))
    assert again["call_seconds"] == 24


def test_voice_turn_stops_when_free_minutes_are_gone(session):
    user = _learner(session, 881)
    asyncio.run(voice_turn(session, user, scene="cafe", text="", history=[]))
    row = session.scalar(select(UsageDay).where(UsageDay.user_id == user.id))
    assert row is not None
    row.call_seconds = 180
    session.commit()
    with pytest.raises(ServiceError) as caught:
        asyncio.run(voice_turn(session, user, scene="cafe", text="Hello", history=[]))
    assert caught.value.status == 429
