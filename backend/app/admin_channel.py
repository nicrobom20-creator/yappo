"""Send a channel post through the admin bot. The Mini App never uses the learner bot for this."""

import logging

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ChannelPost
from app.services import ServiceError

logger = logging.getLogger("yappo.admin_channel")


async def telegram_method(token: str, method: str, data: dict, files: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            if files:
                response = await client.post(url, data=data, files=files)
            else:
                response = await client.post(url, json=data)
    except httpx.HTTPError as error:
        raise ServiceError(502, "Telegram не ответил. Попробуй ещё раз.") from error
    try:
        body = response.json() if response.content else {}
    except ValueError:
        body = {}
    if response.status_code >= 400 or not body.get("ok"):
        detail = str(body.get("description") or "Telegram не принял пост")
        raise ServiceError(502, detail[:200])
    return body


def clean_post(text: str) -> str:
    body = (text or "").strip()
    if not body:
        raise ServiceError(400, "Напиши текст поста")
    if len(body) > 3500:
        raise ServiceError(400, "Текст длиннее 3500 знаков")
    return body


async def deliver_post(
    session: Session,
    *,
    telegram_id: int,
    text: str,
    photo: bytes | None,
    filename: str,
    preview: bool,
) -> dict:
    settings = get_settings()
    token = (settings.admin_bot_token or "").strip()
    if not token:
        raise ServiceError(503, "ADMIN_BOT_TOKEN не задан")
    body = clean_post(text)
    channel = (settings.yappo_channel or "@yappolang").strip() or "@yappolang"
    chat = str(telegram_id) if preview else channel
    photo_bytes = photo or b""
    if photo_bytes and len(photo_bytes) > 5_000_000:
        raise ServiceError(400, "Фото больше 5 МБ")
    if photo_bytes and len(body) > 1000:
        raise ServiceError(400, "Сократи подпись к фото до 1000 знаков или убери фото")
    if photo_bytes:
        await telegram_method(
            token,
            "sendPhoto",
            {"chat_id": chat, "caption": body},
            files={"photo": (filename or "post.jpg", photo_bytes, "application/octet-stream")},
        )
    else:
        await telegram_method(token, "sendMessage", {"chat_id": chat, "text": body})
    kind = "preview" if preview else "publish"
    session.add(ChannelPost(
        telegram_id=telegram_id,
        kind=kind,
        channel=chat,
        text=body[:500],
        has_photo=bool(photo_bytes),
    ))
    session.commit()
    logger.info("channel %s telegram_id=%s chat=%s photo=%s", kind, telegram_id, chat, bool(photo_bytes))
    return {"ok": True, "channel": channel, "kind": kind}
