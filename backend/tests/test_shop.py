from app import db
from app.config import get_settings
from app.models import User


def test_wardrobe_spends_coins_and_locks_premium(client, monkeypatch):
    monkeypatch.setenv("OWNER_TELEGRAM_ID", "0")
    get_settings.cache_clear()
    created = client.post(
        "/api/auth/register",
        json={"email": "tailor@example.com", "password": "secretpass", "name": "Швея"},
    )
    assert created.status_code == 200, created.text
    token = created.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    database = db.SessionLocal()
    try:
        user = database.get(User, created.json()["user"]["id"])
        user.coins = 80
        database.commit()
    finally:
        database.close()

    shop = client.get("/api/shop", headers=headers)
    assert shop.status_code == 200
    assert shop.json()["coins"] == 80
    cape = next(item for item in shop.json()["items"] if item["id"] == "cape")
    assert cape["locked"] is True

    denied = client.post("/api/shop/buy", headers=headers, json={"item_id": "cape"})
    assert denied.status_code == 403

    bought = client.post("/api/shop/buy", headers=headers, json={"item_id": "scarf"})
    assert bought.status_code == 200, bought.text
    assert bought.json()["coins"] == 30
    worn = client.post("/api/shop/equip", headers=headers, json={"item_id": "scarf"})
    assert worn.status_code == 200
    assert worn.json()["equipped"]["neck"] == "scarf"
    assert worn.json()["user"]["outfit"] == "scarf"
    scarf = next(item for item in worn.json()["items"] if item["id"] == "scarf")
    assert scarf["slot"] == "neck"
    assert scarf["equipped"] is True

    poor = client.post("/api/shop/buy", headers=headers, json={"item_id": "cape"})
    assert poor.status_code == 403
    from app.wardrobe import grant_chapter_gift

    database = db.SessionLocal()
    try:
        user = database.get(User, created.json()["user"]["id"])
        gift = grant_chapter_gift(database, user, 1)
        database.commit()
        assert gift == "ribbon"
        assert user.coins == 30 + 20
    finally:
        database.close()
    bought_boost = client.post("/api/shop/boost", headers=headers, json={"item_id": "double"})
    assert bought_boost.status_code == 200, bought_boost.text
    assert bought_boost.json()["user"]["boosts"]["double"] == 1
    get_settings.cache_clear()


def test_coins_and_equipment_are_serialized(client):
    from concurrent.futures import ThreadPoolExecutor

    auth = client.post("/api/auth/demo", json={"device_id": "test-outfit"}).json()
    headers = {"Authorization": "Bearer " + auth["token"]}
    with db.SessionLocal() as session:
        user = session.get(User, auth["user"]["id"])
        user.coins = 100
        session.commit()

    def post(path, item):
        return client.post("/api/shop/" + path, headers=headers, json={"item_id": item})

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: post("buy", "scarf"), range(3)))
        assert sorted(r.status_code for r in results) == [200, 409, 409]
        assert post("buy", "beret").json()["coins"] == 5
        assert all(r.is_success for r in pool.map(lambda i: post("equip", i), ("beret", "scarf")))
    profile = client.get("/api/me", headers=headers).json()
    assert set(profile["outfits"]) == {"beret", "scarf"}
    assert profile["coins"] == 5
    assert post("buy", "pin-venice").status_code == 404
    assert post("equip", "pin-venice").status_code == 403


def test_city_pins_require_real_progress(session):
    from app.models import Progress
    from app.wardrobe import earned_pins, PIN_CHAPTERS, equip_item, shop_payload
    user = User(telegram_id=781521, referral_code="pin-user", language="en", coins=21)
    session.add(user)
    session.flush()
    required = list(PIN_CHAPTERS["pin-london"][0])
    for key in required[:-1]:
        session.add(Progress(user_id=user.id, node_id=key))
    assert not earned_pins(session, user)
    session.add(Progress(user_id=user.id, node_id=required[-1]))
    assert earned_pins(session, user) == {"pin-london"}
    equip_item(session, user, "pin-london")
    session.commit()
    assert shop_payload(session, user)["equipped"]["accessory"] == "pin-london"
    assert user.coins == 21
