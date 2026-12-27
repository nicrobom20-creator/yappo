from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings

_engine = None
SessionLocal: sessionmaker[Session] | None = None


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    """Render gives postgresql:// or postgres://. psycopg v3 needs the +psycopg driver."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _make_engine():
    url = normalize_database_url(get_settings().database_url)
    kwargs: dict = {"future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 5}
        if url.endswith(":memory:") or url == "sqlite://":
            kwargs["poolclass"] = StaticPool
    else:
        kwargs["pool_pre_ping"] = True
    return create_engine(url, **kwargs)


def reset_engine() -> None:
    global _engine, SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = _make_engine()
    SessionLocal = sessionmaker(bind=_engine, autoflush=True, expire_on_commit=False)


def get_engine():
    if _engine is None:
        reset_engine()
    return _engine


def _apply_ddl(engine, statements: list[str]) -> None:
    if not statements:
        return
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def init_db() -> None:
    from app import models  # noqa: F401

    engine = get_engine()
    Base.metadata.create_all(engine)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    _migrate_users(engine, inspector, tables)
    _migrate_usage(engine, inspector, tables)
    _migrate_payments(engine, inspector, tables)
    _migrate_game_results(engine, inspector, tables)
    _migrate_partners(engine, inspector, tables)
    _migrate_mistakes(engine, inspector, tables)
    _migrate_promo(engine, inspector, tables)
    if "completed_at" not in {col["name"] for col in inspector.get_columns("trip_stops")}:
        when = "TIMESTAMP" if engine.dialect.name == "postgresql" else "DATETIME"
        _apply_ddl(engine, [f"ALTER TABLE trip_stops ADD COLUMN completed_at {when}"])
    if "language" not in {col["name"] for col in inspector.get_columns("duels")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE duels ADD COLUMN language VARCHAR(8) NOT NULL DEFAULT 'en'"))
    _backfill_public_ids()
    _backfill_wardrobe()


def _migrate_users(engine, inspector=None, tables: set[str] | None = None) -> None:
    """create_all does not add columns to a table that already exists."""
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    if "users" not in tables:
        return
    have = {column["name"] for column in inspector.get_columns("users")}
    dialect = engine.dialect.name
    trial = "BOOLEAN NOT NULL DEFAULT FALSE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 0"
    kids = trial
    when_users = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
    columns = {
        "email": "VARCHAR(255)",
        "password_hash": "VARCHAR(255) DEFAULT ''",
        "public_id": "VARCHAR(16)",
        "languages": "VARCHAR(64) DEFAULT ''",
        "english_level": "VARCHAR(32) DEFAULT ''",
        "study_goal": "VARCHAR(32) DEFAULT ''",
        "placement_level": "VARCHAR(32) DEFAULT ''",
        "trial_used": trial,
        "coins": "INTEGER NOT NULL DEFAULT 0",
        "equipped": "VARCHAR(32) DEFAULT ''",
        "last_chest_date": "DATE",
        "acquisition_source": "VARCHAR(24) NOT NULL DEFAULT ''",
        "private_profile": kids,
        "kids_mode": kids,
        "boost_freeze": "INTEGER NOT NULL DEFAULT 0",
        "boost_double": "INTEGER NOT NULL DEFAULT 0",
        "look_name": "VARCHAR(32) DEFAULT ''",
        "look_tint": "VARCHAR(16) DEFAULT ''",
        "streak_ping_date": "DATE",
        "freeze_week": "VARCHAR(12) DEFAULT ''",
        "last_league": "VARCHAR(16) DEFAULT ''",
        "reminders_on": "BOOLEAN NOT NULL DEFAULT TRUE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 1",
        "streak_freeze_week": "VARCHAR(12) DEFAULT ''",
        "equipped_slots": "TEXT DEFAULT ''",
        "claimed_sets": "TEXT DEFAULT ''",
        "age_band": "VARCHAR(16) DEFAULT ''",
        "consent_terms_at": when_users,
        "consent_voice_at": when_users,
        "crackers": "INTEGER NOT NULL DEFAULT 0",
        "pet_joy": "INTEGER NOT NULL DEFAULT 82",
        "pet_full": "INTEGER NOT NULL DEFAULT 70",
        "pet_energy": "INTEGER NOT NULL DEFAULT 88",
        "pet_since": "DATE",
        "pet_tick": "DATE",
        "shield_on": "DATE",
        "shield_month": "VARCHAR(7) DEFAULT ''",
        "shield_used": "INTEGER NOT NULL DEFAULT 0",
        "autorenew": "BOOLEAN NOT NULL DEFAULT TRUE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 1",
        "mistake_ping": "DATE",
        "partner_id": "INTEGER",
        "partner_link_id": "INTEGER",
        "cefr": "VARCHAR(8) DEFAULT ''",
        "level_override": "VARCHAR(8) DEFAULT ''",
        "adaptive_answers": "INTEGER NOT NULL DEFAULT 0",
        "last_lesson_key": "VARCHAR(64) DEFAULT ''",
    }
    stmts = [f"ALTER TABLE users ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have]
    idxs = {idx["name"] for idx in inspector.get_indexes("users")}
    if "uq_users_email" not in idxs:
        stmts.append("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email ON users (email)")
    if "uq_users_public_id" not in idxs:
        stmts.append("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_public_id ON users (public_id)")
    _apply_ddl(engine, stmts)


def _migrate_partners(engine, inspector=None, tables: set[str] | None = None) -> None:
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    if "partners" not in tables:
        return
    have = {column["name"] for column in inspector.get_columns("partners")}
    dialect = engine.dialect.name
    flag = "BOOLEAN NOT NULL DEFAULT FALSE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 0"
    when = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
    columns = {
        "channel_url": "VARCHAR(160) NOT NULL DEFAULT ''",
        "promotion": "VARCHAR(300) NOT NULL DEFAULT ''",
        "submitted_at": when,
        "require_verified_email": flag,
        "application_number": "INTEGER NOT NULL DEFAULT 0",
        "payout_review_id": "VARCHAR(32) NOT NULL DEFAULT ''",
        "email": "VARCHAR(255) DEFAULT ''",
        "phone": "VARCHAR(20) DEFAULT ''",
        "password_hash": "VARCHAR(255) DEFAULT ''",
        "email_verified": flag,
        "phone_verified": flag,
        "verified_telegram_id": "BIGINT",
        "failed_logins": "INTEGER NOT NULL DEFAULT 0",
        "locked_until": when,
        "contact_token": "VARCHAR(64) DEFAULT ''",
        "contact_purpose": "VARCHAR(16) DEFAULT ''",
        "pending_chat": "BIGINT",
        "code_hash": "VARCHAR(64) DEFAULT ''",
        "code_expires": when,
        "code_tries": "INTEGER NOT NULL DEFAULT 0",
        "audience_tier": "VARCHAR(16) DEFAULT ''",
        "tg_chat_id": "BIGINT",
        "notify_sales": "BOOLEAN NOT NULL DEFAULT TRUE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 1",
        "notify_token": "VARCHAR(64) DEFAULT ''",
        "notify_expires": when,
    }
    stmts = [f"ALTER TABLE partners ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have]
    idxs = {idx["name"] for idx in inspector.get_indexes("partners")}
    if "ix_partners_email" not in idxs:
        stmts.append("CREATE INDEX IF NOT EXISTS ix_partners_email ON partners (email)")
    if "ix_partners_phone" not in idxs:
        stmts.append("CREATE INDEX IF NOT EXISTS ix_partners_phone ON partners (phone)")
    if "ix_partners_notify_token" not in idxs:
        stmts.append("CREATE INDEX IF NOT EXISTS ix_partners_notify_token ON partners (notify_token)")
    if "partner_accruals" in tables:
        accruals = {column["name"] for column in inspector.get_columns("partner_accruals")}
        if "pending_fee_share_rate" not in accruals:
            stmts.append("ALTER TABLE partner_accruals ADD COLUMN pending_fee_share_rate VARCHAR(32)")
    _apply_ddl(engine, stmts)


def _migrate_promo(engine, inspector=None, tables: set[str] | None = None) -> None:
    """New promo tables come from create_all. Existing ones only gain missing columns."""
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    dialect = engine.dialect.name
    flag = "BOOLEAN NOT NULL DEFAULT TRUE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 1"
    flag_off = "BOOLEAN NOT NULL DEFAULT FALSE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 0"
    when = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
    stmts: list[str] = []
    if "partner_promo_codes" in tables:
        have = {column["name"] for column in inspector.get_columns("partner_promo_codes")}
        columns = {
            "tier": "VARCHAR(16) DEFAULT 'micro'",
            "reward_json": "TEXT DEFAULT '{}'",
            "max_uses": "INTEGER",
            "uses": "INTEGER NOT NULL DEFAULT 0",
            "expires_at": when,
            "active": flag,
            "created_at": when,
        }
        stmts.extend(f"ALTER TABLE partner_promo_codes ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have)
        idxs = {idx["name"] for idx in inspector.get_indexes("partner_promo_codes")}
        if "uq_partner_promo_codes_code" not in idxs:
            stmts.append("CREATE UNIQUE INDEX IF NOT EXISTS uq_partner_promo_codes_code ON partner_promo_codes (code)")
        if "ix_partner_promo_codes_partner" not in idxs:
            stmts.append("CREATE INDEX IF NOT EXISTS ix_partner_promo_codes_partner ON partner_promo_codes (partner_id)")
    if "promo_redemptions" in tables:
        have = {column["name"] for column in inspector.get_columns("promo_redemptions")}
        columns = {
            "attributed": flag_off,
            "reward_snapshot_json": "TEXT DEFAULT '{}'",
            "created_at": when,
        }
        stmts.extend(f"ALTER TABLE promo_redemptions ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have)
        idxs = {idx["name"] for idx in inspector.get_indexes("promo_redemptions")}
        if "uq_promo_redemptions_user" not in idxs:
            stmts.append("CREATE UNIQUE INDEX IF NOT EXISTS uq_promo_redemptions_user ON promo_redemptions (user_id)")
        if "uq_promo_redemptions_user_code" not in idxs:
            stmts.append("CREATE UNIQUE INDEX IF NOT EXISTS uq_promo_redemptions_user_code ON promo_redemptions (user_id, code_id)")
    if "promo_attempts" in tables:
        idxs = {idx["name"] for idx in inspector.get_indexes("promo_attempts")}
        if "ix_promo_attempts_user" not in idxs:
            stmts.append("CREATE INDEX IF NOT EXISTS ix_promo_attempts_user ON promo_attempts (user_id)")
        if "ix_promo_attempts_created" not in idxs:
            stmts.append("CREATE INDEX IF NOT EXISTS ix_promo_attempts_created ON promo_attempts (created_at)")
    _apply_ddl(engine, stmts)


def _migrate_usage(engine, inspector=None, tables: set[str] | None = None) -> None:
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    if "usage_days" not in tables:
        return
    have = {column["name"] for column in inspector.get_columns("usage_days")}
    columns = {
        "hints": "INTEGER NOT NULL DEFAULT 0",
        "call_seconds": "INTEGER NOT NULL DEFAULT 0",
    }
    _apply_ddl(engine, [f"ALTER TABLE usage_days ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have])


def _migrate_payments(engine, inspector=None, tables: set[str] | None = None) -> None:
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    if "payments" not in tables:
        return
    have = {column["name"] for column in inspector.get_columns("payments")}
    dialect = engine.dialect.name
    flag = "BOOLEAN NOT NULL DEFAULT FALSE" if dialect == "postgresql" else "INTEGER NOT NULL DEFAULT 0"
    when = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
    columns = {
        "method": "VARCHAR(16) DEFAULT 'rollypay'",
        "charge_id": "VARCHAR(128)",
        "recurring": flag,
        "subscription_until": when,
        "gift_code": "VARCHAR(16) DEFAULT ''",
        "gift_claimed_by": "INTEGER",
    }
    stmts = [f"ALTER TABLE payments ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have]
    idxs = {idx["name"] for idx in inspector.get_indexes("payments")}
    if "uq_payments_charge_id" not in idxs:
        stmts.append("CREATE UNIQUE INDEX IF NOT EXISTS uq_payments_charge_id ON payments (charge_id)")
    _apply_ddl(engine, stmts)


def _migrate_mistakes(engine, inspector=None, tables: set[str] | None = None) -> None:
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    if "mistakes" not in tables:
        return
    have = {column["name"] for column in inspector.get_columns("mistakes")}
    dialect = engine.dialect.name
    when = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
    columns = {
        "error_type": "VARCHAR(16) DEFAULT ''",
        "interval_days": "INTEGER NOT NULL DEFAULT 1",
        "due_at": when,
    }
    _apply_ddl(engine, [f"ALTER TABLE mistakes ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have])


def _migrate_game_results(engine, inspector=None, tables: set[str] | None = None) -> None:
    inspector = inspector or inspect(engine)
    tables = tables if tables is not None else set(inspector.get_table_names())
    if "game_results" not in tables:
        return
    have = {column["name"] for column in inspector.get_columns("game_results")}
    columns = {
        "plays_on": "DATE",
        "day_plays": "INTEGER NOT NULL DEFAULT 0",
        "day_coins": "INTEGER NOT NULL DEFAULT 0",
    }
    _apply_ddl(engine, [f"ALTER TABLE game_results ADD COLUMN {name} {ddl}" for name, ddl in columns.items() if name not in have])


def _backfill_wardrobe() -> None:
    from app.wardrobe import backfill_equipped

    if SessionLocal is None:
        return
    session = SessionLocal()
    try:
        backfill_equipped(session)
        session.commit()
    finally:
        session.close()


def _backfill_public_ids() -> None:
    from app.ids import new_public_id
    from app.models import User

    if SessionLocal is None:
        return
    session = SessionLocal()
    try:
        missing = session.scalars(select(User).where(User.public_id.is_(None))).all()
        for user in missing:
            for _ in range(8):
                code = new_public_id()
                taken = session.scalar(select(User.id).where(User.public_id == code))
                if taken is None:
                    user.public_id = code
                    break
        session.commit()
    finally:
        session.close()


def get_session() -> Iterator[Session]:
    if SessionLocal is None:
        reset_engine()
    assert SessionLocal is not None
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
