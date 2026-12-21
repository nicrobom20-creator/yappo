from datetime import datetime, timedelta

import pytest

from app.content import ordered_nodes
from app.games import finish_dialogue, finish_memory, games_home, memory_pairs, scene_script
from app.models import GameResult, User
from app.services import ServiceError


def _person(session, level="start", telegram_id=6100):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"g{telegram_id}",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        timezone="Europe/Moscow",
        english_level=level,
        placement_level=level,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def test_each_language_has_thirty_everyday_lessons():
    for code in ("en", "fr", "es", "de", "zh"):
        lessons = [node for node in ordered_nodes(code) if node["kind"] == "lesson"]
        assert len(lessons) >= 30
        kinds = {step["type"] for lesson in lessons for step in lesson["steps"]}
        assert {"choice", "speak", "listen", "build"} <= kinds


def test_memory_pairs_follow_the_level(session):
    easy = memory_pairs(_person(session, "start", 6101), 6)
    hard = memory_pairs(_person(session, "confident", 6102), 6)
    assert len(easy) == 6
    assert len(hard) == 6
    assert {item["front"] for item in easy} != {item["front"] for item in hard}
    assert any(item["front"] == "Hello" for item in easy)
    assert all(item["back"] for item in easy)


def test_memory_stores_best_score_and_xp(session):
    user = _person(session, telegram_id=6103)
    first = finish_memory(session, user, moves=8, seconds=40, pairs=6)
    assert first["xp"] > 0
    assert first["best_moves"] == 8
    session.refresh(user)
    gained = user.xp
    second = finish_memory(session, user, moves=12, seconds=50, pairs=6)
    session.refresh(user)
    assert second["best_moves"] == 8
    row = session.query(GameResult).filter_by(user_id=user.id, game="memory").one()
    assert row.played == 2
    assert row.best_score >= second["score"]
    home = games_home(session, user)
    assert home["memory"]["best_moves"] == 8
    assert user.xp >= gained


def test_dialogue_level_and_premium_gate(session):
    beginner = _person(session, telegram_id=6201)
    script = scene_script(beginner, "cafe")
    assert script["beats"][0]["choices"][0] == "A tea, please."
    advanced = _person(session, "confident", 6202)
    assert scene_script(advanced, "cafe")["beats"][0]["choices"][0].startswith("Could I")
    home = games_home(session, beginner)
    locked = [item for item in home["scenes"] if item["locked"]]
    free = [item for item in home["scenes"] if not item["locked"]]
    assert len(free) == 2
    assert len(locked) == 3
    with pytest.raises(ServiceError) as error:
        finish_dialogue(session, beginner, "shop", ["x", "y", "z"])
    assert error.value.status == 403
    beginner.premium_until = datetime.utcnow() + timedelta(days=2)
    session.commit()
    beats = scene_script(beginner, "shop")["beats"]
    result = finish_dialogue(session, beginner, "shop", [beat["choices"][0] for beat in beats])
    assert result["score"] == 3
    assert result["xp"] > 0
    weak = finish_dialogue(session, beginner, "shop", ["nope", "nope", "nope"])
    assert weak["score"] == 0
    assert weak["best_score"] == result["best_score"]
