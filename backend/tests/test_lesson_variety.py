"""Regression tests for the drills, actual exchanges and review scheduling."""
import json
from datetime import datetime, timedelta, timezone
from itertools import groupby

import pytest

from app.checkpoints import questions_for
from app.content import LANGUAGES, get_node, ordered_nodes
from app.course_pace import BANDS, Track
from app.course_workshop import TOPICS, outcome
from app.daily import daily_payload, daily_tasks
from app.leveling import steps_for
from app.models import StudyCheck, User
from app.practice import shuffle_steps


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_identical_workshop_routes_and_safe_reactions(language):
    for band, placement in zip(BANDS, ("start", "base", "confident")):
        user = Track(band) if language == "en" else User(language=language, placement_level=placement)
        lessons = [node for node in ordered_nodes(language)
                   if node["kind"] == "lesson" and "-workshop-" in node["id"]]
        routes = set()
        for node in lessons:
            steps = steps_for(node["id"], user)
            routes.add(tuple(step["type"] for step in steps))
            for step, shuffled in zip(steps, shuffle_steps(steps)):
                if "cue" in step:
                    assert len({b["reply"] for b in step["beats"]}) == 2
                    assert {b["text"]: b["reply"] for b in step["beats"]} == {
                        b["text"]: b["reply"] for b in shuffled["beats"]}
        assert len(routes) == len(lessons) == 12
        for slug, *_ in TOPICS:
            node = get_node(f"{language}-workshop-{slug}")
            prompt, answers, explanation = outcome(language, slug)
            question, = [q for q in questions_for(node, user) if q["prompt"] == prompt]
            assert question["options"][question["key"]] == answers[0]
            assert question["explanation"] == explanation


@pytest.mark.parametrize("band", BANDS)
def test_short_drills_and_real_london_exchange(band):
    user = Track(band)
    for node in ordered_nodes("en"):
        steps = steps_for(node["id"], user)
        for kind, group in groupby(steps, key=lambda step: step["type"]):
            if kind in {"build", "listen", "speak"}:
                assert len(list(group)) <= 2, node["id"]
    opener = steps_for("en-1-choice", user)[0]
    assert opener["cue"] and len({beat["reply"] for beat in opener["beats"]}) == 2
    assert len(questions_for(get_node("en-1-choice"), user)) >= 2


def test_daily_keeps_one_fresh_slot_and_rotates_abandoned_reviews(session):
    user = User(telegram_id=37820, referral_code="variety", language="en",
                onboarded=True, timezone="UTC", mascot="parrot")
    session.add(user)
    session.flush()
    now = datetime(2026, 8, 11, 12, tzinfo=timezone.utc)
    items = [dict(prompt=prompt, options=["yes", "no"], key=0, explanation="Да", _needs_review=True)
             for prompt in ("задача А", "задача Б", "задача В")]
    session.add(StudyCheck(user_id=user.id, node_id="en-1-choice", questions=json.dumps(items),
                           token="variety", mistakes=3, started_at=now.replace(tzinfo=None)))
    seen = []
    for offset in range(3):
        moment = now + timedelta(days=offset)
        tasks = daily_payload(user, moment, session=session)["tasks"]
        assert [bool(t.get("repeat")) for t in tasks] == [True, False, False, False]
        assert tasks[1]["prompt"] == daily_tasks("en", moment.date())[1]["prompt"]
        assert tasks[0]["prompt"] == daily_payload(user, moment, session=session)["tasks"][0]["prompt"]
        seen.append(tasks[0]["prompt"])
    assert len(set(seen)) == 3
    assert not daily_payload(user, now + timedelta(days=16), session=session)["tasks"][0].get("repeat")


def test_a_single_sticky_mistake_cannot_fill_consecutive_days(session):
    user = User(telegram_id=37821, referral_code="solo", language="fr", onboarded=True, timezone="UTC")
    session.add(user)
    session.flush()
    now = datetime(2026, 9, 15, 13, tzinfo=timezone.utc)
    item = dict(prompt="Un mot", options=["слово","чай"], key=0, explanation="Слово", _needs_review=True)
    session.add(StudyCheck(user_id=user.id, node_id="fr-1-choice", questions=json.dumps([item]),
                           token="solo", mistakes=1, started_at=now.replace(tzinfo=None)))
    assert daily_payload(user, now, session=session)["tasks"][0]["repeat"]
    assert not daily_payload(user, now + timedelta(days=1), session=session)["tasks"][0].get("repeat")
    assert daily_payload(user, now + timedelta(days=2), session=session)["tasks"][0]["repeat"]
