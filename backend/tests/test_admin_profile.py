import json
from datetime import date, datetime, timedelta

from app.admin_profile import profile_facts, source_label
from app.content import LANGUAGES, NODES
from app.models import Achievement, Mistake, Payment, Progress, UsageDay, User, WordCard


def _account(session, n):
    user = User(telegram_id=n, referral_code=f"test{n}")
    session.add(user)
    session.flush()
    return user


def test_new_account_has_no_invented_activity_or_source(session):
    user = _account(session, 1)
    facts = profile_facts(session, user)
    assert facts == {
        "source_label": "Не указан", "lessons_completed": 0, "lesson_mistakes": 0,
        "recent_lessons": [], "achievements": 0, "words": 0, "review_phrases": 0,
        "chats": 0, "call_seconds": 0, "call_turns": 0, "paid_count": 0, "paid_rub": "0.00",
        "paid_stars": 0, "invalid_payments": 0,
    }
    user.partner_id = 17  # promo attribution does not prove a signup source
    assert source_label(user) == "Не указан"
    user.acquisition_source = "ad_story"
    assert source_label(user) == "Видео"
    user.acquisition_source = "private token"
    assert source_label(user) == "Не указан"
    user.partner_link_id = 14
    assert source_label(user) == "Партнёрская ссылка"
    user.partner_link_id = None
    user.referred_by_id = 22
    assert source_label(user) == "Приглашение друга"


def test_course_only_latest_three_and_lifetime_totals_are_scoped(session):
    user, other = _account(session, 1), _account(session, 2)
    start = datetime(2026, 12, 3, 10)
    ids = [key for key, node in NODES.items() if node["kind"] == "lesson"][:4]
    story = next(key for key, node in NODES.items() if node["kind"] == "story")
    for n, key in enumerate([*ids, story, "unknown-node"]):
        session.add(Progress(user_id=user.id, node_id=key, mistakes=n, xp=n * 5,
                             completed_at=start + timedelta(hours=n)))
    session.add_all([
        Progress(user_id=other.id, node_id=ids[0], mistakes=99),
        Achievement(user_id=user.id, code="first_lesson"),
        Achievement(user_id=other.id, code="chat"),
        WordCard(user_id=user.id, front="private", back="private"),
        WordCard(user_id=other.id, front="private", back="private"),
        Mistake(user_id=user.id, phrase="private", misses=3),
        Mistake(user_id=user.id, phrase="recovered", misses=0),
        Mistake(user_id=other.id, phrase="private", misses=2),
        UsageDay(user_id=user.id, day=date(2026, 12, 1), chats=4, call_seconds=12),
        UsageDay(user_id=user.id, day=date(2026, 12, 2), chats=2, call_seconds=24),
        UsageDay(user_id=other.id, day=date(2026, 12, 2), chats=99, call_seconds=120),
    ])
    session.flush()
    facts = profile_facts(session, user)
    assert facts["lessons_completed"] == 4 and facts["lesson_mistakes"] == 6
    assert facts["recent_lessons"] == [
        dict(title=f"{LANGUAGES[NODES[ids[n]]['language']]['name']} · {NODES[ids[n]]['title']}",
             mistakes=n, xp=n * 5, completed_at=(start + timedelta(hours=n)).isoformat())
        for n in (3, 2, 1)
    ]
    assert facts["words"] == facts["review_phrases"] == facts["achievements"] == 1
    assert facts["chats"] == 6 and facts["call_seconds"] == 36 and facts["call_turns"] == 3
    assert "private" not in json.dumps(facts)


def test_amounts_are_scoped_separate_and_exact_across_all_paid_orders(session):
    user, other = _account(session, 1), _account(session, 2)
    payments = [(user, "RUB", "0.10", "paid", False)] * 15 + [
        (user, "RUB", "199.99", "paid", False), (user, "XTR", "199", "paid", False),
        (user, "XTR", "1999", "paid", False), (user, "RUB", "10.00", "paid", True),
        (user, "XTR", "199", "refunded", False), (user, "RUB", "99", "chargeback", False),
        (user, "RUB", "199", "pending", False), (other, "RUB", "100", "paid", False),
        (user, "XTR", "0.99", "paid", False), (user, "USD", "123", "paid", False),
        (user, "RUB", "NaN", "paid", False), (user, "RUB", "-1", "paid", False),
    ]
    for n, (buyer, currency, amount, status, test) in enumerate(payments):
        session.add(Payment(user_id=buyer.id, order_id=f"private-{n}", amount=amount, currency=currency,
                            status=status, plan="month", is_test=test, pay_url="private", payment_id="private"))
    session.flush()
    facts = profile_facts(session, user)
    assert facts["paid_count"] == 18
    assert facts["paid_rub"] == "201.49" and facts["paid_stars"] == 2198
    assert facts["invalid_payments"] == 4
    assert "private" not in json.dumps(facts)
