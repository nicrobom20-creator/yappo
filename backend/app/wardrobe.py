"""Coin shop and wardrobe. Art is drawn in the app, so nothing is fetched."""

import json

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import OwnedItem, Progress, User
from app.content import LANGUAGES, chapters_for, place_for
from app.services import ServiceError, is_premium
from app.studio import london_complete

SLOTS = ("head", "face", "neck", "body", "accessory")

# slot, rarity, set. Legendary is every former Premium-only piece.
CATALOG = [
    {"id": "ribbon", "name": "Лента", "price": 30, "premium": False, "blurb": "Тонкая лента на шее.", "slot": "neck", "rarity": "common", "set": "london"},
    {"id": "scarf", "name": "Шарф", "price": 50, "premium": False, "blurb": "Тёплый шарф для прогулки.", "slot": "neck", "rarity": "rare", "set": "newyork"},
    {"id": "star", "name": "Звезда", "price": 40, "premium": False, "blurb": "Маленькая звезда у уха.", "slot": "accessory", "rarity": "common", "set": "sydney"},
    {"id": "beret", "name": "Берет", "price": 45, "premium": False, "blurb": "Парижский берет, чуть набок.", "slot": "head", "rarity": "common", "set": None},
    {"id": "cap", "name": "Кепка", "price": 40, "premium": False, "blurb": "Кепка с козырьком.", "slot": "head", "rarity": "common", "set": None},
    {"id": "beanie", "name": "Шапка", "price": 45, "premium": False, "blurb": "Мягкая зимняя шапка.", "slot": "head", "rarity": "common", "set": None},
    {"id": "sunhat", "name": "Шляпа", "price": 55, "premium": False, "blurb": "Летняя шляпа с полями.", "slot": "head", "rarity": "rare", "set": None},
    {"id": "holly", "name": "Веточка", "price": 35, "premium": False, "blurb": "Зимняя веточка у уха.", "slot": "head", "rarity": "common", "set": None},
    {"id": "bloom", "name": "Цветок", "price": 35, "premium": False, "blurb": "Весенний цветок.", "slot": "face", "rarity": "common", "set": None},
    {"id": "glasses", "name": "Очки", "price": 40, "premium": False, "blurb": "Круглые очки.", "slot": "face", "rarity": "common", "set": None},
    {"id": "shades", "name": "Тёмные очки", "price": 50, "premium": False, "blurb": "Очки от яркого дня.", "slot": "face", "rarity": "rare", "set": None},
    {"id": "blush", "name": "Румянец", "price": 25, "premium": False, "blurb": "Тёплый румянец на щеках.", "slot": "face", "rarity": "common", "set": None},
    {"id": "bowtie", "name": "Бабочка", "price": 45, "premium": False, "blurb": "Маленькая бабочка на шее.", "slot": "neck", "rarity": "common", "set": None},
    {"id": "earrings", "name": "Серьги", "price": 30, "premium": False, "blurb": "Две капли у щёк.", "slot": "face", "rarity": "common", "set": None},
    {"id": "satchel", "name": "Сумка", "price": 60, "premium": False, "blurb": "Сумка через плечо.", "slot": "accessory", "rarity": "rare", "set": None},
    {"id": "trench", "name": "Тренч", "price": 80, "premium": False, "blurb": "Лондонский плащ.", "slot": "body", "rarity": "epic", "set": "london"},
    {"id": "hoodie", "name": "Худи", "price": 70, "premium": False, "blurb": "Нью-йоркское худи.", "slot": "body", "rarity": "rare", "set": "newyork"},
    {"id": "linen", "name": "Лён", "price": 70, "premium": False, "blurb": "Сиднейская льняная рубашка.", "slot": "body", "rarity": "rare", "set": "sydney"},
    {"id": "wrap", "name": "Накидка", "price": 75, "premium": False, "blurb": "Римская накидка на плечах.", "slot": "body", "rarity": "rare", "set": "rome"},
    {"id": "snow", "name": "Снежинка", "price": 40, "premium": False, "blurb": "Зимняя брошь.", "slot": "accessory", "rarity": "common", "set": None},
    {"id": "cape", "name": "Плащ", "price": 150, "premium": True, "blurb": "Только с Premium.", "slot": "body", "rarity": "legendary", "set": None},
    {"id": "crown", "name": "Корона", "price": 200, "premium": True, "blurb": "Золотой ободок. Только с Premium.", "slot": "head", "rarity": "legendary", "set": None},
    {"id": "lantern", "name": "Фонарь", "price": 180, "premium": True, "blurb": "Тёплый свет у плеча. Только с Premium.", "slot": "accessory", "rarity": "legendary", "set": None},
    {"id": "velvet", "name": "Бархат", "price": 170, "premium": True, "blurb": "Бархатный ворот. Только с Premium.", "slot": "neck", "rarity": "legendary", "set": None},
    {"id": "signet", "name": "Печатка", "price": 160, "premium": True, "blurb": "Золотая печатка. Только с Premium.", "slot": "accessory", "rarity": "legendary", "set": None},
    {"id": "micpin", "name": "Значок эфира", "price": 0, "premium": False, "promo": True, "blurb": "Открывается промокодом партнёра.", "slot": "accessory", "rarity": "rare", "set": None},
    {"id": "studiocap", "name": "Кепка студии", "price": 0, "premium": False, "promo": True, "blurb": "Редкий набор автора. Только по промокоду.", "slot": "head", "rarity": "epic", "set": "studio"},
    {"id": "goldmic", "name": "Золотой микрофон", "price": 0, "premium": False, "promo": True, "blurb": "Редкий набор автора. Только по промокоду.", "slot": "accessory", "rarity": "epic", "set": "studio"},
    {"id": "nightjacket", "name": "Ночной пиджак", "price": 0, "premium": False, "promo": True, "blurb": "Редкий набор автора. Только по промокоду.", "slot": "body", "rarity": "epic", "set": "studio"},
]

SETS = [
    {"id": "london", "name": "Лондон", "items": ["trench", "ribbon"], "bonus_coins": 30},
    {"id": "newyork", "name": "Нью-Йорк", "items": ["hoodie", "scarf"], "bonus_coins": 30},
    {"id": "sydney", "name": "Сидней", "items": ["linen", "star"], "bonus_coins": 30},
    {"id": "rome", "name": "Рим", "items": ["wrap"], "bonus_coins": 40},
    {"id": "studio", "name": "Студия", "items": ["studiocap", "goldmic", "nightjacket"], "bonus_coins": 50},
]

BOOSTS = [
    {"id": "freeze", "name": "Заморозка серии", "price": 40, "blurb": "Один пропущенный день не сбрасывает серию."},
    {"id": "double", "name": "Двойной опыт", "price": 30, "blurb": "Следующий новый урок даёт вдвое больше XP."},
]

CHAPTER_GIFTS = {
    1: ("ribbon", 20, "Лондон"),
    2: ("scarf", 30, "Нью-Йорк"),
    3: ("star", 40, "Сидней"),
}


def _souvenirs():
    pins = {}
    requirements = {}
    for language in LANGUAGES:
        for unit in chapters_for(language):
            fallback, label = place_for(unit["id"])
            key = unit.get("city") or fallback
            if key == "streets":
                continue
            name = unit.get("city_name") or label
            pin = "pin-" + key
            pins[pin] = dict(id=pin, name=name, slot="accessory", rarity="epic", premium=False,
                             blurb="Заверши раздел в этом городе", price=0, set=None, souvenir=key)
            requirements.setdefault(pin, []).append(frozenset(node["id"] for node in unit["nodes"]))
    return pins, requirements


PINS, PIN_CHAPTERS = _souvenirs()
TRIP_PIN = "pin-london-trip"
PINS[TRIP_PIN] = dict(id=TRIP_PIN, name="Крылья Лондона", souvenir="london-trip",
                      slot="accessory", rarity="epic", premium=False, price=0, set=None,
                      blurb="Собери три штампа в поездке по Лондону")


def earned_pins(session: Session, user: User) -> set[str]:
    # Includes chapters completed before the wardrobe update. No extra XP or coin grants.
    done = set(session.scalars(select(Progress.node_id).where(Progress.user_id == user.id)))
    pins = {pin for pin, units in PIN_CHAPTERS.items() if any(unit <= done for unit in units)}
    if london_complete(session, user):
        pins.add(TRIP_PIN)
    return pins


def _by_id(item_id: str) -> dict | None:
    return next((row for row in CATALOG if row["id"] == item_id), None)


def _owned(session: Session, user: User) -> set[str]:
    rows = session.scalars(select(OwnedItem.item_id).where(OwnedItem.user_id == user.id)).all()
    return set(rows)


def _claimed(user: User) -> list[str]:
    try:
        data = json.loads(user.claimed_sets or "[]")
    except json.JSONDecodeError:
        return []
    return [str(item) for item in data] if isinstance(data, list) else []


def empty_slots() -> dict[str, str]:
    return {slot: "" for slot in SLOTS}


def read_slots(user: User) -> dict[str, str]:
    """Per-slot ids. A legacy single `equipped` string is copied into its slot once."""
    slots = empty_slots()
    raw = (user.equipped_slots or "").strip()
    if raw:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            for slot in SLOTS:
                slots[slot] = str(data.get(slot) or "")
            return slots
    legacy = (user.equipped or "").strip()
    item = _by_id(legacy) if legacy and not legacy.startswith("{") else None
    if item:
        slots[item["slot"]] = legacy
        user.equipped_slots = json.dumps(slots, ensure_ascii=False)
    return slots


def write_slots(user: User, slots: dict[str, str]) -> None:
    clean = {slot: str(slots.get(slot) or "") for slot in SLOTS}
    user.equipped_slots = json.dumps(clean, ensure_ascii=False)
    user.equipped = next((clean[slot] for slot in ("body", "head", "neck", "face", "accessory") if clean[slot]), "")


def backfill_equipped(session: Session) -> None:
    rows = session.scalars(
        select(User).where(User.equipped != "", or_(User.equipped_slots == "", User.equipped_slots.is_(None)))
    ).all()
    for user in rows:
        read_slots(user)


def shop_payload(session: Session, user: User) -> dict:
    owned = (_owned(session, user) - PINS.keys()) | earned_pins(session, user)
    premium = is_premium(user)
    slots = read_slots(user)
    worn = {item_id for item_id in slots.values() if item_id}
    claimed = set(_claimed(user))
    sets = []
    for spec in SETS:
        have = sum(1 for item_id in spec["items"] if item_id in owned)
        sets.append({
            "id": spec["id"],
            "name": spec["name"],
            "items": list(spec["items"]),
            "owned_count": have,
            "total": len(spec["items"]),
            "bonus_coins": spec["bonus_coins"],
            "claimed": spec["id"] in claimed,
        })
    return {
        "coins": user.coins or 0,
        "equipped": slots,
        "premium": premium,
        "boosts": [
            {**item, "owned": (user.boost_freeze or 0) if item["id"] == "freeze" else (user.boost_double or 0)}
            for item in BOOSTS
        ],
        "items": [
            {
                **item,
                "owned": item["id"] in owned,
                "equipped": item["id"] in worn,
                "promo": bool(item.get("promo")),
                "locked": (item["premium"] and not premium) or (bool(item.get("promo")) and item["id"] not in owned),
            }
            for item in [*CATALOG, *PINS.values()]
        ],
        "sets": sets,
    }


def buy_boost(session: Session, user: User, item_id: str) -> dict:
    item = next((row for row in BOOSTS if row["id"] == item_id), None)
    if item is None:
        raise ServiceError(404, "Такого усиления нет")
    if (user.coins or 0) < item["price"]:
        raise ServiceError(400, "Не хватает монет")
    user.coins = (user.coins or 0) - item["price"]
    if item_id == "freeze":
        user.boost_freeze = (user.boost_freeze or 0) + 1
    else:
        user.boost_double = (user.boost_double or 0) + 1
    return shop_payload(session, user)


def buy_item(session: Session, user: User, item_id: str) -> dict:
    item = _by_id(item_id)
    if item is None:
        raise ServiceError(404, "Такой вещи нет")
    if item.get("promo"):
        raise ServiceError(403, "Эта вещь открывается промокодом партнёра")
    if item["premium"] and not is_premium(user):
        raise ServiceError(403, "Этот наряд только с Premium")
    owned = _owned(session, user)
    if item_id in owned:
        raise ServiceError(409, "Уже в гардеробе")
    if (user.coins or 0) < item["price"]:
        raise ServiceError(400, "Не хватает монет")
    user.coins = (user.coins or 0) - item["price"]
    session.add(OwnedItem(user_id=user.id, item_id=item_id))
    session.flush()
    return shop_payload(session, user)


def grant_item(session: Session, user: User, item_id: str) -> bool:
    """Put a catalog piece into the wardrobe. Already owned is a no-op."""
    if _by_id(item_id) is None:
        return False
    if item_id in _owned(session, user):
        return False
    session.add(OwnedItem(user_id=user.id, item_id=item_id))
    session.flush()
    return True


def grant_chapter_gift(session: Session, user: User, index: int) -> str | None:
    """First clear of a chapter gives that city's keepsake and a few coins."""
    gift = CHAPTER_GIFTS.get(index)
    if gift is None:
        return None
    item_id, bonus, _city = gift
    owned = _owned(session, user)
    if item_id not in owned:
        session.add(OwnedItem(user_id=user.id, item_id=item_id))
    user.coins = (user.coins or 0) + bonus
    session.flush()
    return item_id


def equip_item(session: Session, user: User, item_id: str) -> dict:
    item = PINS.get(item_id) or _by_id(item_id)
    if item is None:
        raise ServiceError(404, "Такой вещи нет")
    if item_id in PINS and item_id not in earned_pins(session, user):
        if item_id == TRIP_PIN:
            raise ServiceError(403, item["blurb"])
        raise ServiceError(403, "Сначала заверши раздел в этом городе")
    if item_id not in PINS and item_id not in _owned(session, user):
        raise ServiceError(400, "Сначала купи эту вещь")
    slots = read_slots(user)
    slots[item["slot"]] = item_id
    write_slots(user, slots)
    return shop_payload(session, user)


def unequip_slot(session: Session, user: User, slot: str) -> dict:
    if slot not in SLOTS:
        raise ServiceError(400, "Нет такого слота")
    slots = read_slots(user)
    slots[slot] = ""
    write_slots(user, slots)
    return shop_payload(session, user)


def claim_set(session: Session, user: User, set_id: str) -> dict:
    spec = next((row for row in SETS if row["id"] == set_id), None)
    if spec is None:
        raise ServiceError(404, "Нет такого набора")
    owned = _owned(session, user)
    if any(item_id not in owned for item_id in spec["items"]):
        raise ServiceError(400, "Собери весь набор")
    claimed = _claimed(user)
    if set_id in claimed:
        raise ServiceError(409, "Бонус уже получен")
    claimed.append(set_id)
    user.claimed_sets = json.dumps(claimed, ensure_ascii=False)
    user.coins = (user.coins or 0) + int(spec["bonus_coins"])
    return shop_payload(session, user)
