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
        routes = set()
        for node in workshop["nodes"][1:]:
            steps = steps_for(node["id"], User(language=code))
            route = tuple(step["type"] for step in steps)
            assert {"vocab", "talk", "build", "speak"} <= set(route)
            assert route not in routes
            routes.add(route)
            scene = scene_script(code, "practice-" + node["id"].split("-")[-1])
            assert scene["beats"][0]["model"] == next(s["word"] for s in steps if s["type"] == "vocab")
            assert scene["beats"][1]["model"] == steps[-1]["phrase"]
            for step in steps:
                if step["type"] == "talk":
                    models = {turn["model"]: turn["ok"] for turn in scene["beats"]}
                    assert {b["text"]: b["reply"] for b in step["beats"]} == models


def test_city_trips_have_independent_progress_and_pins():
    from app.course_trips import TRIPS
    from app.content import is_playable
    from app.wardrobe import PIN_CHAPTERS
    from app.models import User
    from app.leveling import steps_for

    for code in LANGUAGES:
        city, name, *_ = TRIPS[code]
        trip = next(c for c in chapters_for(code) if c.get("city") == city)
        assert trip["optional"] and trip["city_name"] == name
        assert len(trip["nodes"]) == 5
        done = set()
        for i, node in enumerate(trip["nodes"]):
            assert is_playable(node["id"], done)
            if i:
                assert not is_playable(node["id"], set())
                steps = steps_for(node["id"], User(language=code))
                card = next(s for s in steps if s["type"] == "vocab")
                hear = next(s for s in steps if s["type"] == "listen")
                assert hear["options"][hear["answer"]] in card["example_ru"]
                assert steps[-1]["phrase"] == card["word"]
                if i == 2:
                    fill = next(s for s in steps if s["type"] == "gap")
                    assert fill["prompt"].replace("____", fill["options"][fill["answer"]]) == card["word"]
                else:
                    build = next(s for s in steps if s["type"] == "build")
                    assert card["word"] == ("" if code == "zh" else " ").join(build["answer"])
                if i == 4:
                    assert len(steps[0]["pairs"]) == 3
            done.add(node["id"])
        assert frozenset(done) in PIN_CHAPTERS["pin-" + city]
        assert is_playable(chapters_for(code)[0]["nodes"][0]["id"], done)
