import json
from datetime import datetime, timedelta, timezone

from app.models import GameRound, Progress, UsageDay, User
from app.review_games import finish_round, list_games, review_pool, start_round
from app.security import sign_session
from app.services import ServiceError
from app.wardrobe import CATALOG, claim_set, equip_item, read_slots, unequip_slot


def _user(session, telegram_id=9100, **extra):
    user = User(
        telegram_id=telegram_id,
        referral_code=f"rg{telegram_id}",
        first_name="Аня",
        language="en",
        mascot="parrot",
        onboarded=True,
        timezone="Europe/Moscow",
        **extra,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _answers(session, round_id):
    row = session.get(GameRound, round_id)
    key = json.loads(row.answer_key)
    game = row.game
    if game == "phrase_rush":
        return {item["id"]: item["text"] for item in key}
    if game == "parrot_mistake":
        return {item["id"]: {"index": item["index"], "word": item["word"]} for item in key}
    return {item["id"]: item["match"] for item in key}


def test_new_student_reviews_the_first_unit_only(session):
    user = _user(session)
    phrases, _pairs = review_pool(session, user)
    blob = " ".join(item["text"] for item in phrases).lower()
    assert "tea" in blob or "hello" in blob
    assert "rome" not in blob
    assert "lifesaver" not in blob


def test_finished_lessons_are_the_only_source(session):
    user = _user(session, 9101)
    session.add(Progress(user_id=user.id, node_id="en-4-listen", mistakes=0, xp=10))
    session.commit()
    phrases, _pairs = review_pool(session, user)
    blob = " ".join(item["text"] for item in phrases).lower()
    assert "rome" in blob
    assert "hello" not in blob


def test_server_scores_once_and_rejects_a_replay_or_a_rush(session):
    user = _user(session, 9102)
    started = start_round(session, user, "phrase_rush")
    perfect = finish_round(session, user, "phrase_rush", started["round_id"], _answers(session, started["round_id"]), 8000)
    assert perfect["correct"] == perfect["total"] > 0
    assert perfect["score"] == 100
    assert perfect["coins_earned"] == 15
    assert perfect["new_best"] is True
    assert perfect["streak"] == 1
    session.refresh(user)
    assert user.streak == 1
    try:
        finish_round(session, user, "phrase_rush", started["round_id"], {}, 8000)
        raise AssertionError("replay should fail")
    except ServiceError as error:
        assert error.status == 409
    rushed = start_round(session, user, "pairs")
    try:
        finish_round(session, user, "pairs", rushed["round_id"], _answers(session, rushed["round_id"]), 200)
        raise AssertionError("too fast should fail")
    except ServiceError as error:
        assert error.status == 400
    try:
        finish_round(session, user, "pairs", rushed["round_id"], {}, 8000)
        raise AssertionError("closed rush should not replay")
    except ServiceError as error:
        assert error.status == 409


def test_coin_cap_still_counts_the_score_and_not_a_lesson(session):
    user = _user(session, 9103)
    today = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=3))).date()
    session.add(UsageDay(user_id=user.id, day=today, lessons=3))
    session.commit()
    last = None
    for _ in range(6):
        started = start_round(session, user, "parrot_mistake")
        last = finish_round(
            session,
            user,
            "parrot_mistake",
            started["round_id"],
            _answers(session, started["round_id"]),
            5000,
        )
    assert last["score"] == 100
    assert last["coins_earned"] == 0
    assert last["best"] == 100
    cards = list_games(session, user)
    parrot = next(item for item in cards if item["id"] == "parrot_mistake")
    assert parrot["plays_today"] == 6
    assert parrot["reward"] == 15
    row = session.query(UsageDay).filter_by(user_id=user.id, day=today).one()
    assert row.lessons == 3
    session.refresh(user)
    assert user.coins == 15 * 5


def test_leaderboard_is_just_the_user_without_friends(client):
    from app.db import SessionLocal

    db = SessionLocal()
    user = _user(db, 9104)
    token = sign_session(user.id, "test-secret")
    db.close()
    board = client.get("/api/games/leaderboard", headers={"Authorization": f"Bearer {token}"})
    assert board.status_code == 200, board.text
    body = board.json()
    assert body["scope"] == "self"
    assert len(body["board"]) == 1
    assert body["board"][0]["you"] is True
    home = client.get("/api/games", headers={"Authorization": f"Bearer {token}"})
    assert [item["id"] for item in home.json()] == ["phrase_rush", "parrot_mistake", "pairs"]


def test_slots_stack_and_a_legacy_string_migrates(session):
    user = _user(session, 9105, coins=200, equipped="trench")
    session.add_all([
        __import__("app.models", fromlist=["OwnedItem"]).OwnedItem(user_id=user.id, item_id="trench"),
        __import__("app.models", fromlist=["OwnedItem"]).OwnedItem(user_id=user.id, item_id="scarf"),
        __import__("app.models", fromlist=["OwnedItem"]).OwnedItem(user_id=user.id, item_id="beret"),
    ])
    session.commit()
    slots = read_slots(user)
    assert slots["body"] == "trench"
    equip_item(session, user, "scarf")
    equip_item(session, user, "beret")
    worn = read_slots(user)
    assert worn["neck"] == "scarf"
    assert worn["head"] == "beret"
    assert worn["body"] == "trench"
    unequip_slot(session, user, "neck")
    assert read_slots(user)["neck"] == ""
    assert read_slots(user)["head"] == "beret"


def test_set_bonus_is_once(session):
    user = _user(session, 9106, coins=0)
    from app.models import OwnedItem

    session.add(OwnedItem(user_id=user.id, item_id="trench"))
    session.commit()
    try:
        claim_set(session, user, "london")
        raise AssertionError("incomplete set should wait")
    except ServiceError as error:
        assert error.status == 400
    session.add(OwnedItem(user_id=user.id, item_id="ribbon"))
    session.commit()
    payload = claim_set(session, user, "london")
    assert payload["coins"] == 30
    london = next(item for item in payload["sets"] if item["id"] == "london")
    assert london["claimed"] is True
    assert london["owned_count"] == london["total"] == 2
    try:
        claim_set(session, user, "london")
        raise AssertionError("bonus should not repeat")
    except ServiceError as error:
        assert error.status == 409
    assert all(item["rarity"] == "legendary" for item in CATALOG if item["premium"])


def test_review_uses_the_hotel_turn_for_the_learners_level(session):
    user = _user(session, 9138, placement_level="talk")
    session.add(Progress(user_id=user.id, node_id="en-life-6", mistakes=0, xp=10))
    session.commit()
    phrases, _pairs = review_pool(session, user)
    assert any("checked out late" in row["text"] for row in phrases)
    assert not any("lifesaver" in row["text"] for row in phrases)
