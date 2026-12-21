"""In-process limits. One uvicorn worker, so a lock in this process is the whole gate."""

import threading
import time

from fastapi import HTTPException, Request

from app.config import get_settings
from app.security import read_session

TOO_MANY = "Слишком много попыток. Подожди немного и попробуй снова."
TOO_MANY_LOGIN = "Слишком много неудачных входов. Подожди немного и попробуй снова."
TOO_MANY_REGISTER = "Слишком много регистраций с этого адреса. Подожди и попробуй снова."
TOO_MANY_DEMO = "Слишком много демо-входов. Подожди немного и попробуй снова."
TOO_MANY_TTS = "Озвучку сейчас просят слишком часто. Подожди минуту."

TTS_PER_MINUTE = 120
TTS_NEW_PER_MINUTE = 40
REGISTER_PER_HOUR = 20
DEMO_PER_MINUTE = 20
LOGIN_PER_MINUTE = 30
LOGIN_FAILS_BEFORE_LOCK = 5


class Limiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._windows: dict[str, list[float]] = {}
        self._login_fails: dict[str, tuple[int, float]] = {}

    def reset(self) -> None:
        with self._lock:
            self._windows.clear()
            self._login_fails.clear()

    def allow(self, key: str, limit: int, period: float, now: float | None = None) -> bool:
        moment = time.monotonic() if now is None else now
        with self._lock:
            bucket = [stamp for stamp in self._windows.get(key, []) if moment - stamp < period]
            if len(bucket) >= limit:
                self._windows[key] = bucket
                return False
            bucket.append(moment)
            self._windows[key] = bucket
            return True

    def login_blocked(self, email: str, now: float | None = None) -> bool:
        moment = time.time() if now is None else now
        with self._lock:
            _count, until = self._login_fails.get(email.strip().lower(), (0, 0.0))
            return until > moment

    def login_fail(self, email: str, now: float | None = None) -> None:
        moment = time.time() if now is None else now
        key = email.strip().lower()
        with self._lock:
            count, _until = self._login_fails.get(key, (0, 0.0))
            count += 1
            locked = 0.0
            if count >= LOGIN_FAILS_BEFORE_LOCK:
                locked = moment + min(30 * (2 ** (count - LOGIN_FAILS_BEFORE_LOCK)), 900)
            self._login_fails[key] = (count, locked)

    def login_ok(self, email: str) -> None:
        with self._lock:
            self._login_fails.pop(email.strip().lower(), None)


limiter = Limiter()


def _first(value: str) -> str:
    return value.split(",")[0].strip()[:80]


def client_ip(request: Request) -> str:
    """Render puts the real client first. Proxy addresses sit further right."""
    for name in ("true-client-ip", "cf-connecting-ip"):
        value = (request.headers.get(name) or "").strip()
        if value:
            return _first(value)
    forwarded = request.headers.get("x-forwarded-for") or ""
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if parts:
        return parts[0][:80]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def session_user_id(request: Request) -> int | None:
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else ""
    if not token:
        return None
    return read_session(token, get_settings().app_secret)


def too_many(message: str) -> HTTPException:
    return HTTPException(status_code=429, detail=message)
