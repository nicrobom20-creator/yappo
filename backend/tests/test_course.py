from app.content import LANGUAGES, chapters_for


REQUIRED = {"vocabulary", "listen", "speak", "match"}


def test_every_language_has_a_playable_first_chapter_and_a_second():
    for code in LANGUAGES:
        chapters = chapters_for(code)
        assert len(chapters) >= 2
        first = chapters[0]
        kinds = [node["kind"] for node in first["nodes"]]
        skills = {node["skill"] for node in first["nodes"] if node["kind"] == "lesson"}
        assert kinds[0] == "story"
        assert kinds.count("story") >= 2
        assert REQUIRED <= skills
        assert len([node for node in first["nodes"] if node["kind"] == "lesson"]) >= 6
        second = chapters[1]
        assert second["nodes"][0]["kind"] == "story"
        assert second["title"]
        assert second["subtitle"]
        assert len(second["nodes"]) >= 2


def test_chinese_vocab_has_pinyin_and_hanzi():
    chapter = chapters_for("zh")[0]
    vocab = next(node for node in chapter["nodes"] if node.get("skill") == "vocabulary")
    for step in vocab["steps"]:
        if step["type"] != "vocab":
            continue
        assert step["word"]
        assert step["reading"]
        assert any("\u4e00" <= char <= "\u9fff" for char in step["word"])


def test_workshops_are_playable_and_do_not_block_existing_routes():
    from app.content import is_playable, scene_script
    from app.leveling import steps_for
    from app.models import User

    for code in LANGUAGES:
        chapters = chapters_for(code)
        workshop = next(ch for ch in chapters if ch.get("optional"))
        assert workshop["optional"] and len(workshop["nodes"]) == 9
        assert is_playable(workshop["nodes"][0]["id"], set())
        done = {n["id"] for chapter in chapters[:-2] for n in chapter["nodes"]}
        assert is_playable(chapters[-1]["nodes"][0]["id"], done)
        for node in workshop["nodes"][1:]:
            steps = steps_for(node["id"], User(language=code))
            assert [step["type"] for step in steps] == ["vocab", "choice", "listen", "build", "speak"]
            scene = scene_script(code, "practice-" + node["id"].split("-")[-1])
            assert scene["beats"][0]["model"] == steps[0]["word"]
            assert scene["beats"][1]["model"] == steps[-1]["phrase"]
