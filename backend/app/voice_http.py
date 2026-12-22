"""One keep-alive pool per application lifespan, only for speech and call providers."""

from contextlib import asynccontextmanager
from contextvars import ContextVar
from http.cookiejar import CookieJar

import httpx
from fastapi import Request


class _NoCookies(CookieJar):
    def extract_cookies(self, response, request):
        # The provider key is sent per request. Never carry cookies between learners.
        return


def voice_pool():
    return httpx.AsyncClient(
        limits=httpx.Limits(max_connections=40, max_keepalive_connections=12, keepalive_expiry=30),
        timeout=20,
        cookies=_NoCookies(),
    )


_current: ContextVar[httpx.AsyncClient | None] = ContextVar("voice_client", default=None)


async def use_voice_pool(request: Request):
    token = _current.set(getattr(request.state, "voice_http", None))
    try:
        yield
    finally:
        _current.reset(token)


@asynccontextmanager
async def provider_client(timeout: float):
    client = _current.get()
    if client is not None:
        # The speech and call handlers also bound total time with asyncio.wait_for.
        yield client
    else:
        # CLI, bot and other non-voice callers may run on different event loops.
        async with httpx.AsyncClient(timeout=timeout) as temporary:
            yield temporary
