from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.analytics import learning_metrics
from app.content import ordered_nodes
from app.models import Progress, UsageDay, User, XpEvent
from app.services import (ServiceError, complete_lesson, demo_telegram_id, get_or_create_user,
                          quests_payload, spend_hint)

NOW = datetime(2026, 8, 17, 15)


def before(session, key, *, paid=False):
    user, _ = get_or_create_user(session, 31009)
    user.language = "en"
    user.onboarded = True
    user.placement_level = "start"
    user.timezone = "UTC"
    if paid:
        user.premium_until = datetime(2099, 1, 1)
    for node in ordered_nodes("en"):
        if node["id"] == key:
            break
        session.add(Progress(user_id=user.id, node_id=node["id"], xp=20, completed_at=NOW-timedelta(days=1)))
    else:
        raise AssertionError(key)
    session.commit()
    return user


@pytest.mark.parametrize("key,paid,opened", [
    ("en-3-speak", False, "en-life"),
    ("en-life-11", False, None),
    ("en-life-11", True, "en-4"),
    ("en-4-listen", True, None),
])
def test_unlocked_chapter_matches_path(session, key, paid, opened):
    user = before(session, key, paid=paid)
    data = complete_lesson(session, user, key, 0, now=NOW)
    assert data["chapter_unlocked"] == opened
    assert (data["next"]["id"] if data["next"] else None) == (opened+"-story" if opened else None)
    again = complete_lesson(session, user, key, 0, now=NOW)
    assert again["replay"] and not again["xp_gained"] and not again["chapter_unlocked"]


@pytest.mark.parametrize("key,expected", [("en-life-1", True), ("en-2-listen", False)])
def test_talk_uses_actual_exercises_and_survives_switch(session, key, expected):
    user = before(session, key)
    data = complete_lesson(session, user, key, 0, now=NOW)
    assert any(q["id"] == "talk" for q in data["quests"]) == expected
    user.language = "zh"
    session.commit()
    assert quests_payload(session, user, NOW)["daily"][2]["done"] == expected
    assert not quests_payload(session, user, NOW+timedelta(days=1))["daily"][2]["done"]
    events = session.scalars(select(XpEvent).where(XpEvent.reason.like("quest:talk:%"))).all()
    assert len(events) == int(expected)


def test_hint_budget_only_for_available_lessons(session):
    user = before(session, "en-1-vocab")
    for key in ("zh-1-vocab", "en-3-speak", "en-4-vocab"):
        with pytest.raises(ServiceError) as error:
            spend_hint(session, user, key, 0, 1, NOW)
        assert error.value.status in (403, 404)
    assert session.scalar(select(UsageDay)) is None
    assert spend_hint(session, user, "en-1-vocab", 0, 1, NOW)["remaining"] == 4


def test_campaign_excludes_old_and_new_demo_profiles(session):
    old, _ = get_or_create_user(session, demo_telegram_id("old-guest-01"))
    old.acquisition_source = "ad_story"
    guest, _ = get_or_create_user(session, demo_telegram_id("new-guest-01"), start_param="ad_studio")
    session.commit()
    assert not guest.acquisition_source
    assert learning_metrics(session, NOW)["campaigns"] == []


def test_personal_flashcards_are_isolated(client):
    def profile(device):
        token = client.post("/api/auth/demo", json={"device_id":device}).json()["token"]
        return {"Authorization": "Bearer " + token}

    a, b = profile("study-profile-a"), profile("study-profile-b")
    card = client.post("/api/words", headers=a, json={"front":"train", "back":"поезд"}).json()
    path = f"/api/words/{card['id']}/grade"
    assert client.post(path, headers=b, json={"ok":True}).status_code == 404
    assert client.post(path, headers=a, json={"ok":True}).json()["box"] == 2


def test_course_steps_and_answer_labels_are_unambiguous():
    import json
    from app.content import LANGUAGES
    from app.leveling import boss_steps, is_city_boss, steps_for
    from app.practice import shuffle_steps

    for code in LANGUAGES:
        for level in ("start", "base", "confident"):
            learner = User(language=code, placement_level=level)
            for node in ordered_nodes(code):
                if node["kind"] != "lesson":
                    continue
                key = node["id"]
                steps = steps_for(key, learner)
                if is_city_boss(node):
                    steps += boss_steps(node, learner)
                assert steps and len({json.dumps(x, sort_keys=True) for x in steps}) == len(steps), key
                for item, mixed in zip(steps, shuffle_steps(steps)):
                    if item["type"] in ("gap", "choice", "speed", "listen"):
                        opts = item["options"]
                        assert len({v.strip(".!? ").casefold() for v in opts}) == len(opts), key
                        assert opts[item["answer"]] == mixed["options"][mixed["answer"]], key
                    elif item["type"] == "match":
                        for side in ("left", "right"):
                            assert len({v[side].strip().casefold() for v in item["pairs"]}) == len(item["pairs"]), key
                    elif item["type"] == "talk":
                        assert sum(bool(b["best"]) for b in item["beats"]) == 1, key
                    elif item["type"] == "build" and item.get("tts"):
                        assert "".join(item["answer"]).replace(" ", "") == item["tts"].replace(" ", ""), key
