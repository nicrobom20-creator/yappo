"""End-to-end calibration of lesson practice against first-attempt checks."""
import json

import pytest
from sqlalchemy import select

from app import db
from app.content import get_node
from app.lesson_adaptation import review_order
from app.models import StudyCheck


def _login(client, level, language="en"):
    token = client.post("/api/auth/demo", json={"device_id": "personal-" + level}).json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    assert client.post("/api/onboarding", json=dict(language=language, mascot="parrot", daily_goal=10,
        placement_level=level, timezone="UTC", consent_voice=False, consent_terms=True, age_band="teen")).is_success


def _pass(client, key, mistakes=()):
    kind = "stories" if key.endswith("story") else "lessons"
    public = client.post(f"/api/study/{key}/check").json()
    with db.SessionLocal() as session:
        raw = session.scalar(select(StudyCheck.questions).filter_by(token=public["token"]))
    questions = json.loads(raw)
    answers = [q["key"] for q in questions]
    url = f"/api/{kind}/{key}/complete"
    if mistakes:
        wrong = [int(not value) if i in mistakes else value for i, value in enumerate(answers)]
        assert client.post(url, json=dict(token=public["token"], answers=wrong)).status_code == 422
    assert client.post(url, json=dict(token=public["token"], answers=answers)).is_success
    return questions


def test_overplacement_eases_practice_without_changing_user_choice(client):
    _login(client, "base")
    _pass(client, "en-1-story", (0, 1))
    lesson = client.get("/api/lessons/en-1-vocab").json()
    assert lesson["band"] == "beginner"
    assert lesson["adaptation"]["mode"] == "support"
    first = next(s for s in lesson["steps"] if s["type"] == "choice")
    assert len(first["options"]) == 2 and first["options"][first["answer"]] == "Hello"
    assert client.get("/api/me").json()["placement_level"] == "base"


def test_personal_choice_uses_first_missed_card_and_matching_hint(client):
    _login(client, "start")
    _pass(client, "en-1-story")
    missed = _pass(client, "en-1-vocab", (0,))[0]
    word, meaning = missed["card"]
    url = "/api/lessons/en-1-choice"
    before = client.get("/api/me").json()
    for _ in range(3):
        data = client.get(url).json()
        assert data["adaptation"]["mode"] == "review"
        assert [s["type"] for s in data["steps"][:2]] == ["talk", "listen"]
        assert data["steps"][1]["tts"] == "Water, please."
        assert client.get(url + "/formats").json()["formats"] == [s["type"] for s in data["steps"]]
        index, item = next((i, s) for i, s in enumerate(data["steps"]) if
                           s.get("prompt") == f"Как сказать «{meaning}»?")
        assert index >= 2
        assert item["options"][item["answer"]] == word
        assert item["explain"] == missed["explanation"]
        assert "_needs_review" not in str(item)
    after = client.get("/api/me").json()
    assert (after["xp"], after["usage"]) == (before["xp"], before["usage"])
    hint = client.post("/api/hints", json=dict(lesson_id="en-1-choice", step_index=index, stage=3))
    assert hint.json()["phrase"] == word
    checked = _pass(client, "en-1-choice")
    assert checked[-1]["prompt"] == "Повторение · " + missed["prompt"]
    assert client.get("/api/lessons/en-1-match").json().get("adaptation") is None


def test_two_clean_checks_offer_reverse_translation(client):
    _login(client, "start")
    _pass(client, "en-1-story")
    earlier = _pass(client, "en-1-vocab")
    assert not client.get("/api/lessons/en-1-choice").json().get("adaptation")
    _pass(client, "en-1-choice")
    lesson = client.get("/api/lessons/en-1-match").json()
    assert lesson["adaptation"]["mode"] == "stretch"
    assert any(step.get("prompt") == f"Как сказать «{q['card'][1]}»?" and
               step["options"][step["answer"]] == q["card"][0] and len(step["options"]) >= 3
               for q in earlier for step in lesson["steps"])
    assert lesson["xp"] == get_node("en-1-match")["xp"]


def test_older_unresolved_miss_outranks_clean_check_and_retires():
    lesson = get_node("en-1-vocab")
    recent = {"prompt": "Привет"}
    past = {"prompt": "Счёт", "_needs_review": True}
    history = [(lesson, [recent]), (lesson, [past])]
    assert review_order(history)[0]["prompt"] == past["prompt"]
    replay = {"prompt": "Повторение · Счёт", "_review": True}
    assert review_order([(lesson, [replay]), *history]) == [recent]
    replay["_needs_review"] = True
    assert review_order([(lesson, [replay]), *history])[0]["prompt"] == "Счёт"

@pytest.mark.parametrize("language", ["en", "de", "fr", "it", "es", "zh"])
def test_failed_new_material_reduces_pressure_for_all_languages(client, language):
    _login(client, "start", language)
    _pass(client, language + "-1-story")
    _pass(client, language + "-1-vocab", (0, 1))
    lesson = client.get("/api/lessons/" + language + "-1-choice").json()
    assert lesson["adaptation"]["mode"] == "support"
    assert not any(step["type"] == "speed" for step in lesson["steps"])
    assert any(step["type"] == "choice" and len(step["options"]) == 2 for step in lesson["steps"])
    assert "_wrong" not in str(lesson) and "_needs_review" not in str(lesson)


def test_support_keeps_the_actual_confused_alternative(monkeypatch):
    from app.lesson_adaptation import adapt

    items = [
        dict(prompt="Спасибо", key=0, options=["Thanks", "Hello", "Bye"],
             _wrong=2, _needs_review=True, explanation="Thanks — спасибо."),
        dict(prompt="Да", key=0, options=["Yes", "No"], _needs_review=True, explanation="Yes — да."),
    ]
    monkeypatch.setattr("app.lesson_adaptation.history", lambda *_: [(get_node("en-1-choice"), items)])
    steps, note = adapt(None, None, "en-1-match", [])
    assert note["mode"] == "support"
    assert steps[0]["options"] == ["Thanks", "Bye"]
    assert steps[0]["answer"] == 0
