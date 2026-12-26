"""Contract between the authored conversations and the personalised course."""
from types import SimpleNamespace

import pytest

from app.checkpoints import questions_for
from app.content import get_node
from app.course_pace import Track
from app.first_encounters import USES, with_context
from app.leveling import steps_for, story_lines
from app.practice import shuffle_steps
from app.services import _cafe_practice


@pytest.mark.parametrize("language", ["en", "fr", "it", "zh", "de", "es"])
def test_first_encounters(language, monkeypatch):
    user = SimpleNamespace(language=language, skill_level=1, level=1, level_choice="beginner", placement_level=0)
    story = f"{language}-1-story"
    lines = story_lines(story, user) or get_node(story)["lines"]
    steps = steps_for(f"{language}-1-vocab", user)
    vocab = [step for step in steps if step["type"] == "vocab"]
    assert len(vocab) == 4
    check = questions_for(get_node(f"{language}-1-vocab"), user)
    assert len(check) == 3
    assert all(question["prompt"] != steps[-1].get("prompt") for question in check)
    for flip in (False, True):
        monkeypatch.setattr("random.shuffle", lambda items: items.reverse() if flip else None)
        task = _cafe_practice(lines)
        assert task["phrase"] == next(line["text"] for line in lines if line["speaker"] == "npc")
        assert task["options"][int(flip)]["id"] == task["answer"]
        assert len({op["text"] for op in task["options"]}) == 2
        assert ("serving" in task) == (language == "en")
        for step in vocab:
            context = with_context(language, step)["context"]
            assert "context" not in step
            assert len(set(context["options"])) == 2
            assert context["options"][context["answer"]] == USES[language][step["word"]][1]
            assert context["answer"] == int(flip) and context["explanation"]
            if "pictures" in context:
                assert dict(zip(context["options"], context["pictures"])) == {"Кофе": "coffee", "Чай": "tea"}
            if step["word"] == "A coffee, please":
                assert step["translation"] == "кофе, пожалуйста"


@pytest.mark.parametrize("band", ["mid", "advanced"])
def test_other_london_conversations_do_not_serve_coffee(band):
    task = _cafe_practice(story_lines("en-1-story", Track(band)))
    assert "serving" not in task


def test_cafe_followup_reverses_the_goal_and_keeps_context_in_the_check(monkeypatch):
    track = Track("beginner")
    key = "en-1-choice"
    monkeypatch.setattr("random.shuffle", lambda rows: rows.reverse())
    drills = shuffle_steps(steps_for(key, track))
    step, = [s for s in drills if s.get("cue") == "For here or to go?"]
    assert "за столик" in step["prompt"]
    takeaway, stay = step["beats"]
    assert not takeaway["best"] and takeaway["text"] == "To go, please." and "с собой" in takeaway["note"]
    assert stay["best"] and stay["text"] == "For here, please." and "в кафе" in stay["note"]
    assert "lid" in takeaway["reply"] and "seat" in stay["reply"]
    # Isolate this exchange so the random checkpoint sample always includes it.
    monkeypatch.setattr("app.checkpoints.steps_for", lambda node_id, user: [step])
    question, = questions_for(get_node(key), track)
    assert step["cue"] in question["prompt"] and step["prompt"] in question["prompt"]
    assert question["options"][question["key"]] == stay["text"]
    assert question["explanation"] == stay["note"]


def test_unrelated_steps_are_preserved():
    for step in ({"type": "vocab", "word": "Bye"}, {"type": "choice", "word": "Hello"}):
        assert with_context("en", step) is step
    assert _cafe_practice([{"speaker": "npc", "text": "Goodbye"}]) is None


def test_gap_has_a_translation_and_one_missing_part():
    from app.course_en import chapters
    gaps = [step for chapter in chapters() for node in chapter["nodes"]
            for step in node.get("steps", []) if step["type"] == "gap"]
    assert len(gaps) >= 5
    for step in gaps:
        assert step["ru"] and step["prompt"].count("____") == 1
        assert step["options"][step["answer"]]


@pytest.mark.parametrize("language", ["en", "fr", "it", "zh", "de", "es"])
def test_writing_task_uses_the_previous_lesson(language):
    from app.first_encounters import FIRST_GAPS

    user = SimpleNamespace(language=language, english_level="start")
    lesson = f"{language}-1-choice"
    words = [x["word"] for x in steps_for(f"{language}-1-vocab", user) if x["type"] == "vocab"]
    for _ in range(3):
        activities = shuffle_steps(steps_for(lesson, user))
        gap, = [step for step in activities if step["type"] == "gap"]
        expected = FIRST_GAPS[lesson][2]
        assert gap["options"][gap["answer"]] == expected
        assert gap["ru"] and gap["prompt"].count("____") == 1
        assert any(expected in w for w in words)
