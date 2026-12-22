import pytest
from app.english_placement import ITEMS, recommend


def answers(indices):
    return {key: choices[int(i not in indices)] for i, (key, _, choices) in enumerate(ITEMS)}


@pytest.mark.parametrize("hits, level", [
    ([], "start"), ([0, 1], "words"), (range(4), "base"), (range(6), "base"),
    ([0, 1, 2, 3, 5, 6], "talk"), (range(8), "confident"),
])
def test_suggested_difficulty(hits, level):
    assert recommend(answers(hits)) == {"level": level, "correct": len(hits), "total": 8}


def test_prelogin_english_test(client):
    url = "/api/placement/english"
    questions = client.get(url).json()["questions"]
    assert len(questions) == 8
    for question, (key, _, options) in zip(questions, ITEMS):
        assert set(question) == {"id", "prompt", "options"}
        assert question["id"] == key
        assert set(question["options"]) == set(options)
        assert len(set(options)) == 4
    for invalid in [{}, dict(answers([]), greeting="x"), dict(answers([]), extra="x")]:
        assert client.post(url, json={"answers": invalid}).status_code == 422
    response = client.post(url, json={"answers": answers(range(8))})
    assert response.json() == {"level": "confident", "correct": 8, "total": 8}


def test_all_english_lessons_adapt_and_preserve_answers():
    from app.content import ordered_nodes, _validate_step
    from app.english_situations import SITUATIONS
    from app.leveling import steps_for
    from app.models import User
    from app.practice import shuffle_steps

    lessons = [node["id"] for node in ordered_nodes("en") if node["kind"] == "lesson"]
    assert len(lessons) >= 42 and set(SITUATIONS).issubset(lessons)
    for lesson in lessons:
        variants = [steps_for(lesson, User(placement_level=level)) for level in ("start", "base", "talk")]
        assert variants[0] != variants[1] != variants[2] and variants[0] != variants[2], lesson
        for steps in variants:
            for step, mixed in zip(steps, shuffle_steps(steps)):
                if step["type"] in {"choice", "gap", "listen", "speed"}:
                    assert step["options"][step["answer"]] == mixed["options"][mixed["answer"]]
            if lesson.startswith("en-life-"):
                assert len(steps) >= 4
                for step in steps:
                    _validate_step(lesson, step, "en")
                by_kind = {step["type"]: step for step in steps}
                vocab, listen, build, speak = (by_kind[k] for k in ("vocab", "listen", "build", "speak"))
                best, = [b for b in by_kind["talk"]["beats"] if b["best"]]
                assert vocab["word"] == best["text"] == " ".join(build["answer"]) == speak["phrase"]
                assert vocab["translation"] == build["ru"] == speak["translation"]
                assert listen["tts"] == best["reply"] != best["text"]
                assert listen["options"][listen["answer"]] == best["note"]
