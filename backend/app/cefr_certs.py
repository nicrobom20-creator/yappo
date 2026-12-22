"""Yappo English Level Certificates: issue, list, and public verification."""

from __future__ import annotations

import json
import secrets
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adaptive import CEFR_SCORE, ensure_ratings, rating_payload
from app.clock import naive_utc
from app.content_bank import CEFR_LEVELS
from app.models import CefrCertificate, User

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _code(level: str) -> str:
    tail = "".join(secrets.choice(ALPHABET) for _ in range(6))
    return f"YP-{level}-{tail}"


def _scores(session: Session, user: User) -> dict:
    rating = rating_payload(session, user)
    return {row["id"]: row["score"] for row in rating["skills"]}


def eligible_levels(session: Session, user: User) -> list[str]:
    ensure_ratings(session, user)
    current = (user.level_override or user.cefr or "A1").upper()
    if not user.adaptive_answers or not user.last_lesson_key:
        return []
    if current not in CEFR_LEVELS:
        current = "A1"
    rank = CEFR_LEVELS.index(current)
    return list(CEFR_LEVELS[: rank + 1])


def serialize_cert(row: CefrCertificate) -> dict:
    scores = {}
    try:
        scores = json.loads(row.scores or "{}")
    except json.JSONDecodeError:
        scores = {}
    issued = row.issued_at.date().isoformat() if row.issued_at else ""
    return {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "level": row.level,
        "scores": scores,
        "issued_at": issued,
        "verify_path": f"/cert/{row.code}",
        "valid": True,
    }


def list_certificates(session: Session, user: User) -> dict:
    rows = session.scalars(
        select(CefrCertificate).where(CefrCertificate.user_id == user.id).order_by(CefrCertificate.issued_at.desc())
    ).all()
    have = {row.level for row in rows}
    return {
        "items": [serialize_cert(row) for row in rows],
        "eligible": [level for level in eligible_levels(session, user) if level not in have],
        "name": user.first_name or "Ученик",
        "cefr": user.cefr or "A1",
        "rating": rating_payload(session, user),
    }


def _err(status: int, detail: str):
    from app.services import ServiceError

    raise ServiceError(status, detail)


def issue_certificate(session: Session, user: User, level: str, name: str = "") -> dict:
    level = (level or "").strip().upper()
    if level not in CEFR_LEVELS:
        _err(400, "Такого уровня нет")
    if level not in eligible_levels(session, user):
        _err(403, "Этот уровень ещё не открыт")
    existing = session.scalar(
        select(CefrCertificate).where(CefrCertificate.user_id == user.id, CefrCertificate.level == level)
    )
    display = " ".join((name or "Ученик").split())[:80]
    if existing:
        return serialize_cert(existing)
    scores = _scores(session, user)
    # A certificate records the snapshot; require the overall band to have reached it
    # unless the learner already holds that CEFR on the profile.
    overall_ok = (user.cefr or "A1") in CEFR_LEVELS and CEFR_LEVELS.index(user.cefr or "A1") >= CEFR_LEVELS.index(level)
    if level not in eligible_levels(session, user) or (not overall_ok and not user.level_override):
        _err(403, "Сначала подтверди уровень уроками")
    for _ in range(12):
        code = _code(level)
        taken = session.scalar(select(CefrCertificate.id).where(CefrCertificate.code == code))
        if taken is None:
            row = CefrCertificate(
                user_id=user.id,
                code=code,
                name=display,
                level=level,
                scores=json.dumps(scores, ensure_ascii=False),
                issued_at=naive_utc(),
            )
            session.add(row)
            session.flush()
            return serialize_cert(row)
    _err(500, "Не удалось выдать код грамоты")
    raise RuntimeError("unreachable")


def verify_certificate(session: Session, code_or_id: str) -> dict:
    raw = (code_or_id or "").strip()
    row = session.scalar(select(CefrCertificate).where(CefrCertificate.code == raw.upper()))
    if row is None:
        _err(404, "Грамота не найдена")
    payload = serialize_cert(row)
    payload.pop("id", None)
    payload.pop("scores", None)
    payload["issuer"] = "Yappo"
    payload["title"] = f"Yappo English Level {row.level}"
    return payload


def seed_level_score(level: str) -> int:
    return CEFR_SCORE.get(level, 140)
