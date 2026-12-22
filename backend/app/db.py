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


def init_db() -> None:
    from app import models  # noqa: F401

    engine = get_engine()
    Base.metadata.create_all(engine)
    _migrate_users(engine)
    _migrate_usage(engine)
    _migrate_payments(engine)
    _migrate_game_results(engine)
    if "language" not in {col["name"] for col in inspect(engine).get_columns("duels")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE duels ADD COLUMN language VARCHAR(8) NOT NULL DEFAULT 'en'"))
    _backfill_public_ids()
    _backfill_wardrobe()


def _migrate_users(engine) -> None:
    """create_all does not add columns to a table that already exists."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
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
    }
    with engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in have:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {ddl}"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email ON users (email)"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_public_id ON users (public_id)"))


def _migrate_usage(engine) -> None:
    inspector = inspect(engine)
    if "usage_days" not in inspector.get_table_names():
        return
    have = {column["name"] for column in inspector.get_columns("usage_days")}
    columns = {
        "hints": "INTEGER NOT NULL DEFAULT 0",
        "call_seconds": "INTEGER NOT NULL DEFAULT 0",
    }
    with engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in have:
                conn.execute(text(f"ALTER TABLE usage_days ADD COLUMN {name} {ddl}"))


def _migrate_payments(engine) -> None:
    inspector = inspect(engine)
    if "payments" not in inspector.get_table_names():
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
    with engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in have:
                conn.execute(text(f"ALTER TABLE payments ADD COLUMN {name} {ddl}"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_payments_charge_id ON payments (charge_id)"))


def _migrate_game_results(engine) -> None:
    inspector = inspect(engine)
    if "game_results" not in inspector.get_table_names():
        return
    have = {column["name"] for column in inspector.get_columns("game_results")}
    columns = {
        "plays_on": "DATE",
        "day_plays": "INTEGER NOT NULL DEFAULT 0",
        "day_coins": "INTEGER NOT NULL DEFAULT 0",
    }
    with engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in have:
                conn.execute(text(f"ALTER TABLE game_results ADD COLUMN {name} {ddl}"))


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
