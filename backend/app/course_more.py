"""Extra everyday lessons so each language has a full beginner-to-intermediate path."""

from app.course_util import build, choice, lesson, listen, match, speak, vocab
from app.phrase_bank import BANK

TITLES = [
    "В кафе",
    "На улице",
    "В магазине",
    "В такси",
    "На рынке",
    "В отеле",
    "В аэропорту",
    "У друга",
    "По телефону",
    "На работе",
    "Вечером",
    "Спросить дорогу",
]

SKILLS = ["vocabulary", "choice", "listen", "build", "speak", "match"]


def _steps(skill: str, phrase: dict, others: list[dict]) -> list[dict]:
    say = phrase["say"]
    ru = phrase["ru"]
    decoy_say = [item["say"] for item in others if item["say"] != say][:3]
    decoy_ru = [item["ru"] for item in others if item["ru"] != ru][:3]
    while len(decoy_say) < 3:
        decoy_say.append("…")
    while len(decoy_ru) < 3:
        decoy_ru.append("не то")
    if skill == "vocabulary":
        return [vocab(say, ru, say, ru, phrase.get("reading") or "")]
    if skill == "choice":
        return [choice(f"Как сказать «{ru}»?", [say, *decoy_say], 0, f"{say} — {ru}.")]
    if skill == "listen":
        return [listen(say, [ru, *decoy_ru], 0, f"{say} — {ru}.")]
    if skill == "build":
        parts = phrase.get("parts") or [say]
        extra = [item["parts"][-1] for item in others if item.get("parts")][:2] or ["…"]
        return [build(ru, parts, extra)]
    if skill == "speak":
        return [speak(say, ru, phrase.get("hint") or "Коротко, как в жизни.")]
    pairs = [(say, ru)]
    for item in others:
        if item["say"] != say:
            pairs.append((item["say"], item["ru"]))
        if len(pairs) == 4:
            break
    return [match("Соедини фразу и смысл", pairs)]


def life_lessons(code: str, have: int) -> list[dict]:
    need = max(0, 30 - have)
    bank = BANK.get(code) or BANK["en"]
    nodes = []
    chapter_id = f"{code}-life"
    for index in range(need):
        phrase = bank[index % len(bank)]
        others = bank[index + 1:index + 5] or bank[:4]
        skill = SKILLS[index % len(SKILLS)]
        title = f"{TITLES[index % len(TITLES)]}"
        nodes.append(lesson(f"{code}-life-{index + 1}", chapter_id, title, skill, _steps(skill, phrase, others), xp=15))
    return nodes
