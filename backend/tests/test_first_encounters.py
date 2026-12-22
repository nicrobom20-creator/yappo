"""Contract between the authored conversations and the personalised course."""
from types import SimpleNamespace

import pytest

from app.checkpoints import questions_for
from app.content import get_node
from app.first_encounters import USES, with_context
from app.leveling import steps_for, story_lines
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


def test_unrelated_steps_are_preserved():
    for step in ({"type": "vocab", "word": "Bye"}, {"type": "choice", "word": "Hello"}):
        assert with_context("en", step) is step
    assert _cafe_practice([{"speaker": "npc", "text": "Goodbye"}]) is None
