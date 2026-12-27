import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app import tts
from app.call_coach import PRACTICE, translation
from app.content import scene_script
from app.course_workshop import DIALOGUES, TOPICS
from app.daily import daily_payload, finish_daily
from app.llm import demo_reply
from app.london_trip import exercise
from app.models import CityTrip, DailyPractice, StudyCheck, TripStop, User, WordCard, WordMemory
from app.security import sign_session
from app.services import ServiceError, _today, serialize_user
from app.studio import journal, trip
from app.words import due_words, grade_word, save_word


def learner(session, key=11222, lang="en"):
    user = User(telegram_id=key, referral_code=f"st{key}", first_name="Тест", language=lang,
                mascot="parrot", onboarded=True, placement_level="talk", timezone="Europe/Moscow")
    session.add(user)
    session.commit()
    return user


def auth():
    from app.db import SessionLocal
    with SessionLocal() as db:
        return {"Authorization": "Bearer " + sign_session(learner(db).id, "test-secret")}


def test_fsrs_retains_existing_dates_and_deduplicates_retries(session):
    user = learner(session)
    today = _today(user)
    legacy = WordCard(user_id=user.id, front="a key", back="ключ", box=3, due=today+timedelta(days=1))
    session.add(legacy)
    session.commit()
    assert due_words(session, user) == []
    legacy.due = today
    card = due_words(session, user)[0]
    assert card["version"] == 0
    assert card["intervals"]["easy"] > card["intervals"]["good"] > card["intervals"]["hard"]
    again = grade_word(session, user, card["id"], grade="again", version=0)
    assert again["version"] == 1
    assert grade_word(session, user, card["id"], grade="good", version=0) == again
    assert json.loads(session.get(WordMemory, card["id"]).state)["stability"] > 0
    done = grade_word(session, user, card["id"], grade="good", version=1)
    assert done["due"] == (today + timedelta(days=again["intervals"]["good"])).isoformat()
    assert not due_words(session, user)
    assert save_word(session, user, "a key", "ключ") == done
    assert save_word(session, user, "a key", "ключ", missed=True)["due"] == today.isoformat()
    with pytest.raises(ServiceError) as err:
        grade_word(session, learner(session, 21111), card["id"], True)
    assert err.value.status == 404


def test_saving_a_stamp_phrase_protects_the_learners_translation_and_review_interval(client):
    headers = auth()
    word = {"front": "What time is breakfast?", "back": "В какое время подают завтрак?"}
    card = client.post("/api/words", headers=headers, json=word).json()
    reviewed = client.post(f"/api/words/{card['id']}/grade", headers=headers,
                           json={"grade": "easy", "version": card["version"]}).json()
    assert reviewed["version"] > card["version"]
    for _ in range(2):
        stored = client.post("/api/words", headers=headers, json={
            "front": word["front"], "back": "Во сколько завтрак?", "keep_existing": True,
        }).json()
        assert stored == reviewed
    assert client.get("/api/words",headers=headers).json()["words"] == []


def test_fsrs_concurrent_grade(client):
    headers = auth()
    card = client.post("/api/words", headers=headers, json={"front":"hotel", "back":"отель"}).json()
    path = f"/api/words/{card['id']}/grade"
    assert client.post(path, headers=headers, json={"grade":"easy"}).status_code == 422

    def send(_):
        return client.post(path, headers=headers, json={"grade":"again", "version":0}).json()["version"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(send, range(4))) == [1,1,1,1]


@pytest.mark.parametrize("language",list(DIALOGUES))
def test_repeat_after_miss_uses_private_stable_snapshot(session, language):
    user = learner(session, lang=language)
    now = datetime(2026, 6, 12, 21, 10, tzinfo=timezone.utc)
    q = dict(prompt="Трудная фраза", options=["нет", "да"], key=1, explanation="Разбор", _needs_review=True)
    check = StudyCheck(user_id=user.id, node_id=f"{language}-intro", questions=json.dumps([q]),
                       token="local", mistakes=1, started_at=now.replace(tzinfo=None))
    session.add(check)
    session.commit()
    public = daily_payload(user, now, session=session)
    first = public["tasks"][0]
    assert first["repeat"] and first["prompt"] == q["prompt"]
    assert not set(first).intersection({"key","answer","audio","explanation","hint","_needs_review"})
    check.questions = "[]"
    session.commit()
    assert daily_payload(user, now, session=session)["tasks"][0]["prompt"] == q["prompt"]
    snapshot = session.get(DailyPractice, (user.id,language,_today(user,now)))
    answers = {task["id"]:task["answer"] for task in json.loads(snapshot.tasks)}
    assert finish_daily(session,user,answers,now)["xp"] == 8
    assert not finish_daily(session,user,answers,now)["xp"]
    assert journal(session,user,now)["correct"] == 4
    assert not daily_payload(user,now+timedelta(days=1),session=session)["tasks"][0].get("repeat")


def test_daily_carries_missed_item_not_corrected_retry(session):
    user = learner(session)
    now = datetime(2026, 6, 12, 9, tzinfo=timezone.utc)
    first = daily_payload(user, now, session=session)["tasks"][0]
    snapshot = session.get(DailyPractice, (user.id,user.language,_today(user,now)))
    answers = {task["id"]:task["answer"] for task in json.loads(snapshot.tasks)}
    wrong = next(o for o in first["options"] if o != answers[first["id"]])
    finish_daily(session,user,{**answers,first["id"]:wrong},now)
    finish_daily(session,user,answers,now)
    assert journal(session,user,now)["correct"] == 3
    assert daily_payload(user,now+timedelta(days=1),session=session)["tasks"][0]["prompt"] == first["prompt"]
    assert journal(session,user,now)["detail"] is None
    user.premium_until = now.replace(tzinfo=None) + timedelta(days=2)
    assert journal(session,user,now)["detail"]["practice"][0]["correct"] == 0


def test_london_per_skill_and_resume(session):
    user = learner(session)
    q = trip(session,user)
    assert q["levels"] == [1,1,1] and "answer" not in q["task"]
    q = trip(session,user,"easier",q["token"])
    assert q["levels"] == [0,1,1]
    q = trip(session,user,"text",q["token"])
    assert q["task"]["transcript"]
    q = trip(session,user,"answer",q["token"],"К пятому")
    assert q["first"] == ["text"]
    q = trip(session,user,"answer",q["token"],"do")
    assert not q["feedback"]["ok"]
    assert trip(session,user)["position"] == 1
    q = trip(session,user,"answer",q["token"]," DOES ")
    assert q["levels"] == [0,0,1]
    for i in range(2,9):
        task = exercise(i,q["levels"][i%3])
        q = trip(session,user,"answer",q["token"],task["answer"])
        assert q["feedback"]["ok"] and q["done"] == (i+1)//3
        if i==5:
            assert q["levels"] == [0,0,2]
    assert not q.get("task")
    assert journal(session,user)["collection"] == 3
    assert trip(session,user,"restart",q["token"])["done"] == 3
    assert not user.xp
    with pytest.raises(ServiceError):
        trip(session, learner(session, 11223, "de"))


def test_journal_counts_old_stamps_but_does_not_invent_this_weeks_study(session):
    user = learner(session)
    session.add(TripStop(user_id=user.id, city="london", stop=1, day=_today(user)-timedelta(days=12)))
    session.commit()
    saved = journal(session, user)
    assert saved["collection"] == 1 and saved["active"] == saved["lessons"] == 0
    opened = trip(session, user)
    assert journal(session, user)["why"].startswith("Начни")
    trip(session, user, "answer", opened["token"], exercise(0, opened["levels"][0])["answer"])
    assert journal(session, user)["why"].startswith("Продолжи")


def test_one_turn_one_advance(client):
    headers = auth()
    q = client.post("/api/trip",headers=headers,json={"action":"open"}).json()

    def send(_):
        return client.post("/api/trip",headers=headers,
                           json={"action":"answer","token":q["token"],"answer":"Девятый"}).status_code
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(send, range(4))) == [200,409,409,409]
    assert client.post("/api/trip",headers=headers,json={"action":"open"}).json()["position"] == 1


def test_passport_and_free_trip_pin(client):
    headers = auth()
    pin = "pin-london-trip"

    def profile():
        return client.get("/api/me", headers=headers).json()

    def shop(action):
        return client.post("/api/shop/" + action, headers=headers, json={"item_id": pin})

    def answer(q, correct=True):
        task = exercise(q["position"], q["task"]["level"])
        text = task["answer"] if correct else next(x for x in task["options"] if x != task["answer"])
        return client.post("/api/trip", headers=headers,
                           json=dict(action="answer", token=q["token"], answer=text)).json()

    initial = profile()
    assert initial["passport"] == dict(stamps=0, position=0)
    items = client.get("/api/shop", headers=headers).json()["items"]
    wings = next(i for i in items if i["id"] == pin)
    assert wings["name"] == "Крылья Лондона" and wings["souvenir"] == "london-trip"
    assert wings["blurb"] == "Собери три штампа в поездке по Лондону"
    assert wings["slot"] == "accessory" and wings["price"] == 0
    assert not wings["owned"] and not wings["premium"]
    assert shop("buy").status_code == 404
    q = client.post("/api/trip", headers=headers, json={"action": "open"}).json()
    q = answer(q, correct=False)
    assert not q["feedback"]["ok"] and q["passport"] == initial["passport"]
    for pos in range(1, 10):
        q = answer(q)
        expected = dict(stamps=pos // 3, position=pos)
        assert q["passport"] == profile()["passport"] == expected
        if pos % 3 == 0:
            assert q["user"]["passport"] == expected
        else:
            assert "user" not in q
        if pos == 8:
            assert shop("equip").status_code == 403

    worn = shop("equip").json()
    assert worn["equipped"]["accessory"] == pin and pin in worn["user"]["outfits"]
    owned = {i["id"] for i in worn["items"] if i["owned"]}
    assert pin in owned and "pin-london" not in owned
    assert shop("buy").status_code == 404
    q = client.post("/api/trip", headers=headers, json=dict(action="restart", token=q["token"])).json()
    assert q["passport"] == profile()["passport"] == dict(stamps=3, position=0)
    for pos in range(1, 10):
        q = answer(q)
        assert q["passport"] == dict(stamps=3, position=pos) and "user" not in q
    final = profile()
    assert pin in final["outfits"] and shop("equip").status_code == 200
    assert final["coins"] == initial["coins"] and final["xp"] == initial["xp"]


def test_passport_requires_distinct_verified_stops_and_recognizes_existing_trips(session):
    from app.wardrobe import earned_pins

    user, other = learner(session), learner(session, key=11223)
    day = _today(user) - timedelta(days=90)
    for owner, city, stop in [(user, "london", 1), (user, "london", 2), (user, "london", 4),
                              (other, "london", 3), (user, "paris", 3)]:
        session.add(TripStop(user_id=owner.id, city=city, stop=stop, day=day))
    # Neither a stale best score nor an out-of-range position unlocks a pin.
    session.add(CityTrip(user_id=user.id, city="london", state=json.dumps({"best": 3, "pos": 99})))
    session.commit()
    assert serialize_user(session, user)["passport"] == dict(stamps=2, position=0)
    assert not earned_pins(session, user) and not earned_pins(session, other)
    session.add(TripStop(user_id=user.id, city="london", stop=3, day=day))
    session.commit()
    assert earned_pins(session, user) == {"pin-london-trip"}
    user.language = "de"
    assert "passport" not in serialize_user(session, user)
    assert earned_pins(session, user) == {"pin-london-trip"}


def test_all_27_variants():
    for index in range(9):
        for level in range(3):
            task = exercise(index,level)
            assert task["answer"] and task["note"]
            if index%3 == 1:
                assert "___" in task["cue"] and len(task["answer"].split()) == 1
            else:
                assert len(set(task["options"])) == 3
                assert task["answer"] in task["options"]


def test_authored_call_translations():
    for language in DIALOGUES:
        for slug,*_ in TOPICS:
            scene = "practice-"+slug
            script = scene_script(language,scene)
            assert translation(language,script["opening"])
            for beat in script["beats"]:
                assert translation(language,beat["ok"])
                assert PRACTICE[language,beat["model"]]
            answer = demo_reply(language,scene,[],"???")
            assert answer["study"]["front"] == script["beats"][0]["model"]


def test_voice_post_is_private_and_streamed(client, monkeypatch):
    async def stream(text, lang, profile):
        assert profile == "male"
        assert "test@example.com" not in text
        yield b"first"
        yield b"second"

    monkeypatch.setattr(tts,"call_audio",stream)
    body = {"text":"I am test@example.com","lang":"en-GB","voice":"male"}
    assert client.post("/api/tts",json=body).status_code == 401
    response = client.post("/api/tts",json=body,headers=auth())
    assert response.content == b"firstsecond"
    assert response.headers["x-accel-buffering"] == "no"
    assert "no-store" in response.headers["cache-control"]


def test_trip_week_and_pilot_count_first_verified_stop_once(session):
    from app.analytics import pilot_metrics
    from app.engagement import week_dots
    from app.ids import DEMO_ID_BASE
    for key in (11990, DEMO_ID_BASE+90, -44):
        user = learner(session, key)
        q = trip(session,user)
        for i in range(9):
            q = trip(session,user,"answer",q["token"],exercise(i,q["levels"][i%3])["answer"])
        assert journal(session,user)["active"] == 1
        assert journal(session,user)["lessons"] == 3
        assert week_dots(session,user,_today(user))["done"] == 1
        assert user.streak == 1
        q = trip(session,user,"restart",q["token"])
        for i in range(3):
            q = trip(session,user,"answer",q["token"],exercise(i,q["levels"][i%3])["answer"])
        assert journal(session,user)["lessons"] == 3
    assert pilot_metrics(session)==dict(opened=1,first=1,finished=1,daily=0,passed=0)


def test_adaptive_mix_uses_individual_skill_without_repeats(session):
    import random
    from app.adaptive import ensure_ratings, assemble_lesson
    from app.content_bank import BY_ID
    user = learner(session)
    ratings = ensure_ratings(session,user)
    user.cefr = "B1"
    user.adaptive_answers = 12
    for skill, score in (("listening",150),("grammar",780),("speaking",540),("vocab",540)):
        ratings[skill].score = score
    data = assemble_lesson(session,user,"individual",rng=random.Random(12))
    assert len({q["item_id"] for q in data["steps"]}) == len(data["steps"])
    for q in data["steps"]:
        if q["skill"]=="listening":
            assert BY_ID[q["item_id"]]["cefr"] == "A2"
        if q["skill"]=="grammar":
            assert BY_ID[q["item_id"]]["cefr"] == "B2"


def test_homographs_never_replace_another_language(session):
    user = learner(session)
    first = save_word(session, user, "pain", "боль")
    grade_word(session, user, first["id"], grade="easy",version=first["version"])
    user.language = "fr"
    second = save_word(session, user, "pain", "хлеб")
    assert second["id"] != first["id"]
    assert save_word(session, user, "pain", "хлеб") == second
    assert due_words(session, user) == [second]
    assert second["front"] == "pain" and second["language"] == "fr"
    user.language = "en"
    assert save_word(session, user, "pain", "боль")["box"] == 2


def test_tutor_retires_a_weak_skill_after_a_clean_replay(session):
    from app.models import Progress
    from app.services import _tutor_skill
    user = learner(session)
    attempt = StudyCheck(user_id=user.id,node_id="en-1-vocab",questions="[]",token="review",mistakes=1,
                         completed_at=datetime(2026,1,1))
    session.add_all([attempt, Progress(user_id=user.id,node_id="en-1-vocab",mistakes=1)])
    session.commit()
    assert _tutor_skill(session,user)
    attempt.mistakes = 0
    session.commit()
    assert _tutor_skill(session,user) == ""
