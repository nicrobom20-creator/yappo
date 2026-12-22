import hashlib

import pytest
from sqlalchemy import event, select

from app import credit_migration as migration
from app.models import AuditEntry, User


@pytest.fixture
def account(session, monkeypatch):
    session.add_all([
        User(id=11, telegram_id=101, public_id="YP-TESTAA", referral_code="aa", coins=37, xp=100),
        User(id=13, telegram_id=102, public_id="YP-TESTBB", referral_code="bb", coins=100),
    ])
    session.commit()
    monkeypatch.setattr(migration, "RECIPIENT", hashlib.sha256(b"11|YP-TESTAA|101").hexdigest())
    return session.get_bind()


def test_credit_once(session, account):
    assert migration._apply(account, 101)
    assert migration._apply(account, 101)
    session.expire_all()
    user = session.get(User, 11)
    assert (user.coins, user.xp, user.premium_until) == (1_000_037, 100, None)
    assert session.get(User, 13).coins == 100
    entry = session.scalars(select(AuditEntry)).one()
    assert (entry.target, entry.actor, entry.detail) == (11, 0, "release +1000000 before=37 after=1000037")
    user.coins -= 5
    session.commit()
    migration._apply(account, 101)
    session.expire_all()
    assert session.get(User, 11).coins == 1_000_032
    assert session.scalars(select(AuditEntry)).one().id == entry.id


def test_wrong_owner_and_changed_identifier(session, account):
    assert not migration._apply(account, 102)
    assert not migration._apply(account, 404)
    session.get(User, 11).public_id = "YP-TESTCC"
    session.commit()
    assert not migration._apply(account, 101)
    session.expire_all()
    assert session.get(User, 11).coins == 37
    assert session.get(User, 13).coins == 100
    assert session.scalar(select(AuditEntry)) is None


def test_audit_error_rolls_back_balance(session, account):
    def fail(*args):
        raise RuntimeError("no receipt")
    event.listen(AuditEntry, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError, match="no receipt"):
            migration._apply(account, 101)
    finally:
        event.remove(AuditEntry, "before_insert", fail)
    assert session.get(User, 11).coins == 37
    assert session.scalar(select(AuditEntry)) is None
