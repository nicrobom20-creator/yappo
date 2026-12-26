"""Mascots, languages and the playable course."""

from app import course_it
from app.course_de import chapters as de_chapters
from app.course_de import scenes as de_scenes
from app.course_en import chapters as en_chapters
from app.course_en import scenes as en_scenes
from app.course_es import chapters as es_chapters
from app.course_es import scenes as es_scenes
from app.course_fr import chapters as fr_chapters
from app.course_fr import scenes as fr_scenes
from app.course_zh import chapters as zh_chapters
from app.course_zh import scenes as zh_scenes

MASCOTS = {
    "bunny": {
        "id": "bunny",
        "name": "Мими",
        "trait": "Любопытная",
        "blurb": "Ловит новые фразы и переспрашивает, пока слово не станет своим.",
        "map_line": "Ой, а как это будет? Давай узнаем.",
        "order": 0,
    },
    "bear": {
        "id": "bear",
        "name": "Бруно",
        "trait": "Любознательный",
        "blurb": "Тянет в новый город и не даёт бросить тропу на середине.",
        "map_line": "Дальше по тропе. Город сам не откроется.",
        "order": 1,
    },
    "parrot": {
        "id": "parrot",
        "name": "Яппо",
        "trait": "Дружелюбный",
        "blurb": "Главный гид Yappo. Рядом в каждом разговоре, даже если страшно открыть рот.",
        "map_line": "Готов учиться? Вперёд!",
        "order": 2,
    },
    "fox": {
        "id": "fox",
        "name": "Рыжик",
        "trait": "Игривый",
        "blurb": "Превращает повтор в игру и не даёт практике стать скучной.",
        "map_line": "Поймаем фразу, как карту на ветру.",
        "order": 3,
    },
    "cat": {
        "id": "cat",
        "name": "Нора",
        "trait": "Вдумчивая",
        "blurb": "Просит послушать ещё раз и запомнить форму, а не только перевод.",
        "map_line": "Тише. Сначала услышь слово, потом скажи.",
        "order": 4,
    },
    "lumi": {
        "id": "lumi",
        "name": "Люми",
        "trait": "Секретный",
        "blurb": "Спутник автора. Открывается промокодом крупного канала и остаётся в гардеробе.",
        "map_line": "Этот свет ты открыл сам. Пойдём дальше.",
        "order": 5,
        "secret": True,
    },
}

LANGUAGES = {
    "en": {
        "code": "en",
        "name": "Английский",
        "native": "English",
        "city": "Лондон",
        "country": "Англия",
        "tts": "en-GB",
        "place": "лондонском кафе",
    },
    "zh": {
        "code": "zh",
        "name": "Китайский",
        "native": "中文",
        "city": "Пекин",
        "country": "Китай",
        "tts": "zh-CN",
        "place": "пекинской чайной",
    },
    "es": {
        "code": "es",
        "name": "Испанский",
        "native": "Español",
        "city": "Мадрид",
        "country": "Испания",
        "tts": "es-ES",
        "place": "мадридском кафе",
    },
    "de": {
        "code": "de",
        "name": "Немецкий",
        "native": "Deutsch",
        "city": "Берлин",
        "country": "Германия",
        "tts": "de-DE",
        "place": "берлинском кафе",
    },
    "fr": {
        "code": "fr",
        "name": "Французский",
        "native": "Français",
        "city": "Париж",
        "country": "Франция",
        "tts": "fr-FR",
        "place": "парижском кафе",
    },
    "it": dict(code="it", name="Итальянский", native="Italiano", city="Рим",
               country="Италия", tts="it-IT", place="римском кафе"),
}

SCENE_META = {
    "cafe": "Кафе",
    "airport": "Аэропорт",
    "interview": "Собеседование",
    "passport": "Паспортный контроль",
    "restaurant": "Ресторан",
    "hotel": "Отель",
}

# Live call scenes. The parrot answers through the same Gemini/STT path as the cafe.
CALL_SCENES = {
    "passport": {
        "title": "Паспортный контроль",
        "blurb": "Отдай паспорт и скажи, куда летишь",
        "npc": "Officer",
        "opening": "Passport, please. Where are you flying today?",
        "beats": [
            {
                "expect": ["passport", "london", "here", "flying"],
                "model": "Here is my passport. I'm flying to London.",
                "ok": "Thank you. How long are you staying?",
                "nudge": "Try: Here is my passport. I'm flying to London.",
                "note": "Here is my passport — вот паспорт.",
                "hint": "Скажи: Here is my passport. I'm flying to London.",
            },
            {
                "expect": ["week", "days", "three", "holiday", "business"],
                "model": "For one week. I'm on holiday.",
                "ok": "Enjoy your trip.",
                "done": "All clear. Enjoy London.",
                "nudge": "How long? For one week is enough.",
                "note": "For one week — на неделю.",
                "hint": "Скажи: For one week. I'm on holiday.",
            },
        ],
    },
    "restaurant": {
        "title": "Ресторан",
        "blurb": "Закажи еду так, будто ты здесь не первый раз",
        "npc": "Waiter",
        "opening": "Good evening. Are you ready to order?",
        "beats": [
            {
                "expect": ["yes", "soup", "chicken", "please", "order"],
                "model": "Yes. The chicken, please.",
                "ok": "And to drink?",
                "nudge": "Yes, and name a dish: The chicken, please.",
                "note": "The chicken, please — курицу, пожалуйста.",
                "hint": "Скажи: Yes. The chicken, please.",
            },
            {
                "expect": ["water", "tea", "wine", "please"],
                "model": "Just water, please.",
                "ok": "Of course. It will be a few minutes.",
                "done": "Here you are. Enjoy your meal.",
                "nudge": "A drink: Just water, please.",
                "note": "Just water, please — просто воду.",
                "hint": "Скажи: Just water, please.",
            },
        ],
    },
    "hotel": {
        "title": "Отель",
        "blurb": "Ключ, завтрак и спокойный номер",
        "npc": "Reception",
        "opening": "Welcome. Do you have a reservation?",
        "beats": [
            {
                "expect": ["yes", "name", "reservation", "booked"],
                "model": "Yes, a reservation under my name.",
                "ok": "I see it. Breakfast is from seven to ten.",
                "nudge": "Yes, a reservation under my name.",
                "note": "A reservation — бронь.",
                "hint": "Скажи: Yes, a reservation under my name.",
            },
            {
                "expect": ["key", "thank", "wifi", "breakfast"],
                "model": "Thank you. Can I have the key?",
                "ok": "Here is your key. Third floor.",
                "done": "Have a good night.",
                "nudge": "Can I have the key, please?",
                "note": "Can I have the key — можно ключ.",
                "hint": "Скажи: Thank you. Can I have the key?",
            },
        ],
    },
}

_CHAPTERS = {
    "it": course_it.chapters,
    "en": en_chapters,
    "zh": zh_chapters,
    "es": es_chapters,
    "de": de_chapters,
    "fr": fr_chapters,
}
_SCENES = {
    "it": course_it.scenes,
    "en": en_scenes,
    "zh": zh_scenes,
    "es": es_scenes,
    "de": de_scenes,
    "fr": fr_scenes,
}

STEP_TYPES = {"vocab", "choice", "match", "build", "listen", "speak", "gap", "speed", "talk", "dictate"}
CHAPTER_ONE_SKILLS = {"vocabulary", "choice", "match", "build", "listen", "speak"}


def _with_life_lessons(code: str, chapters: list[dict]) -> list[dict]:
    from app.course_more import life_lessons
    from app.course_util import chapter

    have = sum(1 for item in chapters for node in item["nodes"] if node.get("kind") == "lesson")
    gap = max(0, 30 - have)
    if 0 < gap < 4:
        have = 26
    extra = life_lessons(code, have)
    if not extra:
        return chapters
    chapters = list(chapters)
    from app.course_util import story, line

    opener = story(
        f"{code}-life-story",
        f"{code}-life",
        "Живой город",
        [
            line("mascot", "Дальше — обычные ситуации. Короткие фразы, как их говорят на улице.", "wave"),
            line("npc", extra[0]["steps"][0].get("word") or extra[0]["steps"][0].get("phrase") or extra[0]["steps"][0].get("tts") or "Hello", "happy", ""),
            line("mascot", "Послушай и повтори. Без спешки.", "think"),
        ],
    )
    life = chapter(
        f"{code}-life",
        len(chapters) + 1,
        "Живые ситуации",
        "Кафе, улица, магазин, дорога",
        "Договориться в городе",
        "Пройди бытовые уроки — и фразы станут своими.",
        [opener, *extra],
        reward_xp=30,
    )
    if chapters and chapters[-1].get("premium"):
        chapters.insert(len(chapters) - 1, life)
    else:
        chapters.append(life)
    return chapters


def build_catalog() -> dict:
    catalog = {}
    nodes = {}
    for code, factory in _CHAPTERS.items():
        chapters = factory() if code == "it" else _with_life_lessons(code, factory())
        from app.course_workshop import workshop
        from app.course_trips import city_trip

        extra, dialogues = workshop(code, len(chapters) + 1)
        chapters.insert(-1 if chapters[-1].get("premium") else len(chapters), extra)
        trip = city_trip(code, len(chapters) + 1)
        chapters.insert(-1 if chapters[-1].get("premium") else len(chapters), trip)
        scenes = {**_SCENES[code](), **dialogues}
        catalog[code] = {
            "language": LANGUAGES[code],
            "chapters": chapters,
            "scenes": scenes,
        }
        for chapter in chapters:
            for node in chapter["nodes"]:
                if node["id"] in nodes:
                    raise ValueError(f"duplicate node {node['id']}")
                nodes[node["id"]] = {**node, "language": code}
    catalog["_nodes"] = nodes
    return catalog


CATALOG = build_catalog()
NODES: dict = CATALOG["_nodes"]


def language_meta(code: str) -> dict:
    return LANGUAGES[code]


def chapters_for(code: str) -> list[dict]:
    return CATALOG[code]["chapters"]


_PLACES = {
    "en-1": ("london", "Лондон"),
    "en-2": ("newyork", "Нью-Йорк"),
    "en-3": ("sydney", "Сидней"),
    "en-4": ("rome", "Рим"),
    "es-1": ("madrid", "Мадрид"),
    "es-2": ("madrid", "Мадрид"),
    "es-3": ("madrid", "Мадрид"),
    "fr-1": ("paris", "Париж"),
    "fr-2": ("paris", "Париж"),
    "fr-3": ("paris", "Париж"),
    "de-1": ("berlin", "Берлин"),
    "de-2": ("berlin", "Берлин"),
    "de-3": ("berlin", "Берлин"),
    "zh-1": ("beijing", "Пекин"),
    "zh-2": ("beijing", "Пекин"),
    "zh-3": ("beijing", "Пекин"),
}


def place_for(chapter_id: str) -> tuple[str, str]:
    if chapter_id.endswith("-life"):
        return "streets", "Живые ситуации"
    return _PLACES.get(chapter_id, ("streets", "Город"))


def ordered_nodes(code: str) -> list[dict]:
    nodes = []
    for chapter in chapters_for(code):
        nodes.extend(chapter["nodes"])
    return nodes


def get_node(node_id: str) -> dict | None:
    return NODES.get(node_id)


def chapter_by_id(chapter_id: str) -> dict | None:
    code = chapter_id.split("-", 1)[0]
    for chapter in chapters_for(code):
        if chapter["id"] == chapter_id:
            return chapter
    return None


def scenes_for(code: str) -> list[dict]:
    from app.call_coach import translation
    raw = CATALOG[code]["scenes"]
    items = []
    seen = set()
    for key, scene in list(raw.items()) + (list(CALL_SCENES.items()) if code == "en" else []):
        if key in seen:
            continue
        seen.add(key)
        items.append({
            "id": key,
            "title": scene["title"],
            "blurb": scene["blurb"],
            "npc": scene["npc"],
            "opening": scene["opening"],
            "translation": translation(code, scene["opening"]),
            "group": ("Практика · " if key.startswith("practice-") else "") + SCENE_META.get(key, scene["title"]),
        })
    from app.free_talk import scene as free_scene
    items.append(free_scene(code))
    return items


def scene_script(code: str, scene_id: str) -> dict | None:
    if scene_id == "free" and code in LANGUAGES:
        from app.free_talk import scene as free_scene
        return free_scene(code)
    found = CATALOG[code]["scenes"].get(scene_id)
    if found is not None:
        return found
    if code == "en":
        return CALL_SCENES.get(scene_id)
    alias = {"hotel": "practice-room", "restaurant": "practice-menu"}.get(scene_id)
    return CATALOG[code]["scenes"].get(alias)


def node_status(nodes: list[dict], index: int, done: set[str]) -> str:
    node = nodes[index]
    if node["id"] in done:
        return "done"
    # Optional workshops have their own sequence and cannot relock the main route.
    cid = node["chapter_id"]
    workshop = cid.endswith("-workshop")
    required = (item for item in nodes[:index] if
                (item["chapter_id"] == cid if workshop else not item["chapter_id"].endswith("-workshop")))
    if all(item["id"] in done for item in required):
        return "current"
    return "locked"


def is_playable(node_id: str, done: set[str]) -> bool:
    node = get_node(node_id)
    if node is None:
        return False
    nodes = ordered_nodes(node["language"])
    for index, item in enumerate(nodes):
        if item["id"] == node_id:
            return node_status(nodes, index, done) in {"done", "current"}
    return False


def validate_catalog() -> None:
    if set(CATALOG) - {"_nodes"} != set(LANGUAGES):
        raise ValueError("language set mismatch")
    for code in LANGUAGES:
        chapters = chapters_for(code)
        if len(chapters) < 3:
            raise ValueError(f"{code}: need 3 chapters")
        skills = set()
        for chapter in chapters:
            if not chapter["nodes"] or chapter["nodes"][0]["kind"] != "story":
                raise ValueError(f"{chapter['id']}: story must open the chapter")
            lessons = [n for n in chapter["nodes"] if n["kind"] == "lesson"]
            if chapter["index"] == 1 and len(lessons) < 6:
                raise ValueError(f"{chapter['id']}: chapter 1 needs 6 lessons")
            if chapter["index"] > 1 and len(lessons) < 4:
                raise ValueError(f"{chapter['id']}: later chapter is too thin")
            for node in chapter["nodes"]:
                if node["kind"] == "lesson":
                    skills.add(node["skill"]) if chapter["index"] == 1 else None
                    if not node["steps"]:
                        raise ValueError(f"{node['id']}: empty")
                    for step in node["steps"]:
                        _validate_step(node["id"], step, code)
                elif node["kind"] == "story" and len(node["lines"]) < 3:
                    raise ValueError(f"{node['id']}: short story")
        if not CHAPTER_ONE_SKILLS <= skills:
            raise ValueError(f"{code}: chapter 1 skills {skills}")
        for scene_id in ("cafe", "airport", "interview"):
            scene = scene_script(code, scene_id)
            if not scene or len(scene["beats"]) < 3:
                raise ValueError(f"{code} scene {scene_id}")
            if not scene["opening"]:
                raise ValueError(f"{code} {scene_id} opening")


def _validate_step(node_id: str, step: dict, language: str) -> None:
    kind = step.get("type")
    if kind not in STEP_TYPES:
        raise ValueError(f"{node_id}: bad step {kind}")
    if kind == "vocab":
        if not step["word"] or not step["translation"]:
            raise ValueError(f"{node_id}: vocab")
        if language == "zh" and not step.get("reading"):
            raise ValueError(f"{node_id}: pinyin missing for {step['word']}")
    elif kind == "gap":
        options = step["options"]
        if "____" not in step.get("prompt", "") or not (0 <= step["answer"] < len(options)):
            raise ValueError(f"{node_id}: gap")
    elif kind == "speed":
        options = step["options"]
        if not (0 <= step["answer"] < len(options)) or int(step.get("seconds") or 0) < 3:
            raise ValueError(f"{node_id}: speed")
    elif kind == "choice":
        options = step["options"]
        if not (0 <= step["answer"] < len(options)) or len(options) < 2:
            raise ValueError(f"{node_id}: choice")
        if not step.get("explain"):
            raise ValueError(f"{node_id}: explain")
    elif kind == "match":
        if len(step["pairs"]) < 3:
            raise ValueError(f"{node_id}: match")
    elif kind == "build":
        if len(step["answer"]) < 2 or not step.get("ru"):
            raise ValueError(f"{node_id}: build")
    elif kind == "listen":
        if not step["tts"] or not (0 <= step["answer"] < len(step["options"])):
            raise ValueError(f"{node_id}: listen")
    elif kind in {"speak", "dictate"}:
        if not step.get("phrase") or not step.get("translation"):
            raise ValueError(f"{node_id}: {kind}")
    elif kind == "talk":
        beats = step.get("beats", [])
        if (len(beats) < 2 or sum(bool(b.get("best")) for b in beats) != 1
                or not all(b.get("text") and b.get("note") for b in beats)):
            raise ValueError(f"{node_id}: talk")


validate_catalog()
