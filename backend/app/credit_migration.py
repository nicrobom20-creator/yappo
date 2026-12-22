"""One owner-requested game balance adjustment. Remove after the rollout.

No request parameters, exposed mutation route or schema changes. The receipt
stays in the normal audit log, including after this release is retired.
"""
import hashlib
import os
import re
from datetime import datetime, timezone

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.models import AuditEntry, User

ACTION = "coins.credit.9eeaf49f"
DELTA = 1_000_000
# Match all three immutable identifiers without publishing the account IDs.
RECIPIENT = "897712a188966efd2716a1881de590e35ec02056942e9cef3800ac9e0962d689"


def _apply(engine, owner_id):
    account = select(User.id, User.public_id, User.telegram_id, User.coins).where(User.telegram_id == owner_id)
    receipts = select(AuditEntry).where(AuditEntry.action == ACTION)
    with Session(engine) as session, session.begin():
        if engine.dialect.name == "postgresql":
            session.execute(text("SET LOCAL lock_timeout = '2s'"))
            session.execute(text("SET LOCAL statement_timeout = '4s'"))
        user = session.execute(account.with_for_update()).one_or_none()
        if user is None:
            return False
        identity = f"{user.id}|{user.public_id}|{user.telegram_id}".encode()
        if hashlib.sha256(identity).hexdigest() != RECIPIENT:
            return False
        # PostgreSQL READ COMMITTED: competing workers see the receipt after
        # acquiring this same user's row lock. Never recredit after spending.
        prior = session.scalars(receipts).one_or_none()
        if prior is None:
            before = user.coins
            after = session.scalar(
                update(User).where(User.id == user.id, User.coins == before)
                .values(coins=User.coins + DELTA).returning(User.coins)
            )
            if after != before + DELTA:
                raise RuntimeError("Coin update did not match the authorized delta")
            detail = f"release +{DELTA} before={before} after={after}"
            session.add(AuditEntry(actor=0, action=ACTION, target=user.id, detail=detail))

    # Verify the committed balance and the unique receipt in a new transaction.
    with Session(engine) as session:
        receipt = session.scalars(receipts).one_or_none()
        if not receipt or receipt.actor != 0 or receipt.target != user.id:
            return False
        match = re.fullmatch(rf"release \+{DELTA} before=(\d+) after=(\d+)", receipt.detail)
        if not match or int(match[2]) != int(match[1]) + DELTA:
            return False
        saved = session.execute(account).one_or_none()
        return bool(saved and saved.id == user.id and saved.public_id == user.public_id
                    and saved.coins == int(match[2]))


def run(engine, settings):
    now = datetime.now(timezone.utc)
    if not (datetime(2026, 12, 22, 19, 40, tzinfo=timezone.utc) <= now
            < datetime(2026, 12, 22, 22, tzinfo=timezone.utc)):
        return False
    if (engine.dialect.name != "postgresql" or settings.demo_mode or settings.owner_telegram_id <= 0
            or os.getenv("YAPPO_TESTING") or os.getenv("RENDER_SERVICE_ID") != "srv-dbuq5j2jnfac73e0oukg"
            or os.getenv("RENDER_GIT_BRANCH") != "main"
            or not re.fullmatch(r"[a-f0-9]{40}", os.getenv("RENDER_GIT_COMMIT", ""))):
        return False
    return _apply(engine, settings.owner_telegram_id)
