"""Difficulty of the English route, kept separate from XP and CEFR certificates."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import CoursePace, User

BANDS = ("beginner", "mid", "advanced")
START = {"base": "mid", "talk": "mid", "confident": "advanced"}


@dataclass(frozen=True)
class Track:
    band: str
    reason: str = "initial"
    clean: int = 0

    def public(self):
        return {"band": self.band, "reason": self.reason}


def initial(user: User) -> Track:
    return Track(START.get(user.placement_level or user.english_level, "beginner"))


def route(session: Session, user: User) -> Track | User:
    if user.language != "en":
        return user
    row = session.get(CoursePace, (user.id, user.language))
    return Track(row.band, row.reason, row.clean) if row else initial(user)


def save(session: Session, user: User, track: Track) -> None:
    """Caller owns the user lock and commits this with the progress update."""
    row = session.get(CoursePace, (user.id, user.language))
    if row is None:
        row = CoursePace(user_id=user.id, language=user.language)
        session.add(row)
    row.band, row.clean, row.reason = track.band, track.clean, track.reason


def after_check(track: Track, count: int, missed: int) -> Track:
    """Only the first answers to new, server-graded comprehension questions count."""
    rank = BANDS.index(track.band)
    if count < 2:
        return track
    if missed >= 2 and missed * 2 >= count:
        if rank:
            return Track(BANDS[rank - 1], "easier")
        return Track(track.band, "support")
    if missed:
        return Track(track.band, "review")
    # Two independent checks and at least five correct answers before stepping up.
    # A single check has at most three new questions. Stories never raise the level.
    clean = track.clean + count
    # Give the learner more time with everyday dialogue before idioms.
    threshold = 8 if track.band == "mid" else 5
    if clean >= threshold and rank < len(BANDS) - 1:
        return Track(BANDS[rank + 1], "harder")
    return Track(track.band, "steady", min(clean, threshold))
