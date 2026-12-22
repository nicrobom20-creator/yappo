"""Serialize read/modify/write operations inside the caller's transaction."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session


def locked_row(session: Session, model, condition):
    # SQLite ignores FOR UPDATE. Acquire its writer lock before reading state.
    if session.get_bind().dialect.name == "sqlite":
        session.execute(update(model).where(condition).values(id=model.id)
                        .execution_options(synchronize_session=False))
    return session.scalar(select(model).where(condition).with_for_update()
                          .execution_options(populate_existing=True))
