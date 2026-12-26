import json

import pytest
from sqlalchemy import select

from app import db
from app.checkpoints import questions_for
from app.content import _validate_step, get_node, ordered_nodes
from app.course_pace import BANDS, Track, after_check, initial
from app.leveling import boss_steps, effective_band, is_city_boss, steps_for, story_lines
from app.models import StudyCheck, User
from app.practice import shuffle_steps


def test_new_cities_and_stated_level_do_not_force_idioms():
    for level in ("base", "talk"):
        track = initial(User(placement_level=level))
        assert effective_band(track, 1) == effective_band(track, 3) == "mid"
        assert story_lines("en-1-story", track)[1]["text"] == "Would you like anything else?"
        assert "either way" not in str(steps_for("en-1-vocab", track))
        assert "take cards" in str(steps_for("en-2-vocab", track))
    assert initial(User(placement_level="confident")).band == "advanced"
    assert after_check(Track("beginner"), 3, 3).band == "beginner"
    assert after_check(Track("advanced"), 3, 2).band == "mid"
    assert after_check(Track("mid"), 3, 1).band == "mid"
    assert after_check(Track("mid"), 1, 1) == Track("mid")
    progress = after_check(Track("beginner"), 3, 0)
    assert progress.band == "beginner"
    assert after_check(progress, 2, 0).band == "mid"
    assert after_check(progress, 3, 1).clean == 0


@pytest.mark.parametrize("band", BANDS)
def test_live_english_route_has_valid_steps_and_checks(band):
    track = Track(band)
    for item in ordered_nodes("en"):
        node = get_node(item["id"])
        qs = questions_for(node, track)
        assert qs and all(q and q["options"][q["key"]] and q["explanation"] for q in qs), item["id"]
        if item["kind"] == "story":
            continue
        steps = steps_for(item["id"], track)
        if is_city_boss(node):
            steps.extend(boss_steps(node, track))
        assert steps and len({json.dumps(x, sort_keys=True) for x in steps}) == len(steps), item["id"]
        for step, mixed in zip(steps, shuffle_steps(steps)):
            _validate_step(item["id"], step, "en")
            if step["type"] == "build":
                assert not set(step["answer"]).intersection(step.get("extra", []))
            if step.get("options"):
                assert len(set(mixed["options"])) == len(mixed["options"]) >= 2
                assert mixed["options"][mixed["answer"]] == step["options"][step["answer"]]


def login(client, level="base", lang="en"):
    auth = client.post("/api/auth/demo", json={"device_id": "pace-" + level + lang}).json()
    client.headers["Authorization"] = "Bearer " + auth["token"]
    assert client.post("/api/onboarding", json=dict(language=lang, mascot="parrot", daily_goal=10,
             placement_level=level, timezone="UTC", consent_voice=False, consent_terms=True, age_band="teen")).is_success


def start(client, key):
    body = client.post(f"/api/study/{key}/check").json()
    assert all(set(q) == {"prompt", "options"} for q in body["questions"])
    with db.SessionLocal() as session:
        row = session.scalar(select(StudyCheck).filter_by(token=body["token"]))
        answers = [q["key"] for q in json.loads(row.questions)]
    return dict(token=body["token"], answers=answers)


def answer(client, key, data, misses=()):
    path = "stories" if key.endswith("story") else "lessons"
    changed = data["answers"].copy()
    for i in misses:
        changed[i] = int(not changed[i])
    return client.post(f"/api/{path}/{key}/complete", json={**data, "answers": changed})


def test_cafe_orders_follow_ids_and_only_the_story_check_awards_xp(client, monkeypatch):
    login(client, "start")
    key = "en-1-story"
    for reverse in (False, True):
        monkeypatch.setattr("random.shuffle", lambda rows: rows.reverse() if reverse else None)
        task = client.get(f"/api/stories/{key}").json()["practice"]
        assert task["phrase"] == "Hello! What can I get you?"
        assert task["hint"] == "To go — с собой. For here — чтобы выпить здесь."
        out = task["serving"]["outcomes"]
        assert set(out) == {op["id"] for op in task["options"]} == {"a", "b"}
        assert task["options"][int(reverse)] == {"id": task["answer"], "text": "A coffee to go, please."}
        orders = {op["text"]: out[op["id"]] for op in task["options"]}
        to_go = orders["A coffee to go, please."]
        here = orders["A coffee for here, please."]
        assert to_go["vessel"] == "takeaway" and "с собой" in to_go["explanation"]
        assert here["vessel"] == "cup" and "к вашему столику" in here["explanation"]
        assert to_go["reply"] and here["reply"] and to_go["reply"] != here["reply"]
    assert client.get("/api/me").json()["xp"] == 0
    check = start(client, key)
    question, = client.post(f"/api/study/{key}/check").json()["questions"]
    assert question["options"][check["answers"][0]] == task["phrase"]
    assert answer(client, key, check).json()["xp_gained"] == get_node(key)["xp"]
    assert answer(client, key, check).json()["xp_gained"] == 0


def test_first_dialogue_adjusts_once_and_only_new_lessons_advance(client):
    login(client)
    story = "en-1-story"
    first = start(client, story)
    assert len(first["answers"]) == 2
    assert answer(client, story, first, [0, 1]).status_code == 422
    assert start(client, story) == first
    passed = answer(client, story, first).json()
    assert passed["pace_change"] == {"band": "beginner", "reason": "easier"}
    assert passed["user"]["placement_level"] == "base"
    assert "pace_change" not in answer(client, story, first).json()
    vocab = "en-1-vocab"
    lesson = client.get("/api/lessons/" + vocab).json()
    assert lesson["steps"][0]["word"] == "Hello"
    assert lesson["pace"] == passed["pace_change"]
    assert "pace_change" not in answer(client, vocab, start(client, vocab)).json()
    replay = answer(client, vocab, start(client, vocab)).json()
    assert replay["replay"] and replay["xp_gained"] == 0 and "pace_change" not in replay
    key = "en-1-choice"
    clean = start(client, key)
    assert len(clean["answers"]) == 4
    # Miss only the review, then correct it. New material still counts.
    assert answer(client, key, clean, [3]).status_code == 422
    change = answer(client, key, clean).json()
    assert change["pace_change"] == {"band": "mid", "reason": "harder"}
    assert client.get("/api/lessons/en-1-match").json()["band"] == "mid"
    assert "pace_change" not in answer(client, key, clean).json()


def test_single_error_and_retries_do_not_lower_band(client):
    login(client)
    assert answer(client, "en-1-story", start(client, "en-1-story")).is_success
    key = "en-1-vocab"
    data = start(client, key)
    for _ in range(3):
        assert answer(client, key, data, [0]).status_code == 422
    assert "pace_change" not in answer(client, key, data).json()
    assert client.get("/api/lessons/en-1-choice").json()["band"] == "mid"


def test_changing_difficulty_and_language_boundary(client):
    api = "/api/course/pace"
    assert client.patch(api, json={"band": "mid"}).status_code == 401
    login(client, "talk")
    assert client.patch(api, json={"band": "C2"}).status_code == 422
    key = "en-1-story"
    old = start(client, key)
    assert client.patch(api, json={"band": "beginner"}).json()["reason"] == "chosen"
    assert client.get("/api/path").json()["pace"] == {"band": "beginner", "reason": "chosen"}
    assert client.get("/api/stories/"+key).json()["practice"]["phrase"] == "Hello! What can I get you?"
    new = start(client, key)
    assert new["token"] != old["token"]
    assert answer(client, key, old).status_code == 409
    assert answer(client, key, new).is_success
    assert client.get("/api/lessons/en-1-vocab").json()["band"] == "beginner"
    assert client.patch("/api/settings", json={"language": "fr"}).is_success
    assert client.patch(api, json={"band": "advanced"}).status_code == 400
    assert not client.get("/api/stories/fr-1-story").json()["pace"]
    assert client.patch("/api/settings", json={"language": "en"}).is_success
    assert client.get("/api/lessons/en-1-vocab").json()["band"] == "beginner"


def test_recent_missed_item_is_reused_and_game_knows_the_studied_band(client):
    from app.review_games import review_pool

    login(client)
    story = "en-1-story"
    assert answer(client, story, start(client, story)).is_success
    key = "en-1-vocab"
    data = start(client, key)
    original = client.post(f"/api/study/{key}/check").json()["questions"][1]
    assert answer(client, key, data, [1]).status_code == 422
    assert answer(client, key, data).is_success
    assert client.patch("/api/course/pace", json={"band": "beginner"}).is_success
    questions = client.post("/api/study/en-1-choice/check").json()["questions"]
    assert questions[-1]["prompt"] == "Повторение · " + original["prompt"]
    assert set(questions[-1]["options"]) == set(original["options"])
    with db.SessionLocal() as session:
        learner = session.scalar(select(User).where(User.placement_level == "base"))
        phrases, pairs = review_pool(session, learner)
        assert any(p["word"] == "Could I have the bill?" for p in pairs)
        assert not any(p["word"] == "Hello" for p in pairs)


def test_mid_level_needs_more_evidence_before_idioms():
    track = Track("mid")
    track = after_check(after_check(track, 3, 0), 3, 0)
    assert track.band == "mid"
    assert after_check(track, 2, 0).band == "advanced"


@pytest.mark.parametrize("language", ["en", "de", "zh", "fr", "it", "es"])
def test_locked_lesson_preview_contains_only_formats_and_is_read_only(client, language):
    login(client, lang=language)
    path = client.get("/api/path").json()
    before = client.get("/api/me").json()
    lessons = [node for chapter in path["chapters"] if not chapter["premium"]
               for node in chapter["nodes"] if node["kind"] == "lesson" and node["status"] == "locked"]
    assert lessons
    for node in (lessons[0], lessons[-1]):
        url = "/api/lessons/" + node["id"]
        assert client.get(url).status_code == 403
        response = client.get(url + "/formats")
        assert response.is_success
        assert set(response.json()) == {"formats"}
        kinds = response.json()["formats"]
        assert kinds and all(isinstance(kind, str) and kind.isidentifier() for kind in kinds)
        assert client.get(url).status_code == 403
    assert client.get("/api/path").json() == path
    after = client.get("/api/me").json()
    assert (after["xp"], after["usage"]) == (before["xp"], before["usage"])


def test_preview_respects_course_and_access(client):
    endpoint = "/api/lessons/en-1-vocab/formats"
    assert client.get(endpoint).status_code == 401
    login(client)
    assert client.get("/api/lessons/de-1-vocab/formats").status_code == 404
    assert client.get("/api/lessons/en-1-story/formats").status_code == 404
    chapter = next(c for c in client.get("/api/path").json()["chapters"] if c["premium"])
    premium = next(n["id"] for n in chapter["nodes"] if n["kind"] == "lesson")
    assert client.get(f"/api/lessons/{premium}/formats").status_code == 403
    for band in BANDS:
        assert client.patch("/api/course/pace", json={"band":band}).is_success
        actual = client.get(endpoint).json()["formats"]
        assert actual == [s["type"] for s in steps_for("en-1-vocab", Track(band))]
