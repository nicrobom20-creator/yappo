"""FastAPI app: Mini App API, Telegram webhook, RollyPay webhook."""

import asyncio
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Path as PathParam
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, StrictInt, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import course_pace, english_placement, partners_bot
from app.admin_directory import DirectoryIn, directory
from app.admin_service import (
    Access,
    add_admin,
    delete_user,
    grant_premium,
    list_admins,
    list_payments,
    list_subscriptions,
    remove_admin,
    resolve_admin,
    search_users,
    set_can_invite,
    stats as admin_stats,
    user_card,
)
from app import checkpoints
from app.config import get_settings
from app.content import scene_script as call_scene
from app.voice_http import use_voice_pool, voice_pool
from app import db as database
from app.db import get_session, init_db
from app.models import Payment, User
from app.payments import apply_payment_event
from app.practice import grade_placement, placement_questions
from app.security import (
    read_session,
    signature_is_fresh,
    sign_session,
    telegram_webhook_ok,
    telegram_webhook_token,
    verify_rollypay_signature,
    verify_telegram_init_data,
)
from app.wardrobe import buy_boost, buy_item, claim_set, equip_item, shop_payload, unequip_slot
from app.certificate import certificate_payload
from app.chest import chest_status, open_chest
from app.duels import create_duel, join_duel, questions as duel_questions, shadow_duel, submit_duel
from app.league import league_payload
from app.words import due_words, grade_word, save_word
from app.games import finish_dialogue, finish_memory, scene_script
from app.review_games import finish_round, leaderboard as review_leaderboard, list_games, start_round
from app.services import (
    ServiceError,
    demo_telegram_id,
    get_or_create_user,
    leaderboard,
    lesson_formats,
    lesson_payload,
    link_account,
    login_account,
    path_payload,
    public_payload,
    quests_payload,
    referrals_payload,
    register_account,
    scenes_for,
    send_chat,
    serialize_user,
    voice_turn,
    start_checkout,
    sync_checkout,
    start_trial,
    story_payload,
    spend_hint,
    _apply_profile,
)
from app.speech import audio_mime, speech_language, transcribe
from app.tts import VoiceProfile
from app.locking import locked_row

logger = logging.getLogger("yappo")


class TelegramAuthIn(BaseModel):
    init_data: str


class PayoutReviewIn(TelegramAuthIn):
    review_id: str = Field(max_length=32)
    reviewed: Literal[True]


class DemoAuthIn(BaseModel):
    device_id: str
    start_param: str = ""


class ProfileIn(BaseModel):
    language: str | None = None
    mascot: str | None = None
    daily_goal: StrictInt | None = None
    reminder_time: str | None = None
    timezone: str | None = None
    english_level: str | None = None
    study_goal: str | None = None
    languages: list[str] | None = None
    placement_level: str | None = None
    kids_mode: bool | None = None
    private_profile: bool | None = None
    look_name: str | None = None
    look_tint: str | None = None
    age_band: str | None = None
    consent_terms: bool | None = None
    consent_voice: bool | None = None
    reminders: bool | None = None


class AccountIn(BaseModel):
    email: str
    password: str
    name: str = ""


class LoginIn(BaseModel):
    email: str
    password: str


class CoursePaceIn(BaseModel):
    band: Literal["beginner", "mid", "advanced"]


class PlacementIn(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


class ShopIn(BaseModel):
    item_id: str = ""


class SlotIn(BaseModel):
    slot: str = ""


class GameFinishIn(BaseModel):
    round_id: str
    answers: dict = Field(default_factory=dict)
    elapsed_ms: int = 0


class WordIn(BaseModel):
    front: str
    back: str
    keep_existing: bool = False


class TripIn(BaseModel):
    action: Literal["open", "easier", "harder", "text", "answer", "restart"]
    token: str = Field(default="", max_length=32)
    answer: str = Field(default="", max_length=160)


class CallAudioIn(BaseModel):
    voice: VoiceProfile = "female"
    text: str = Field(min_length=1, max_length=400)
    lang: str = Field(default="en", max_length=16)


class WordGradeIn(BaseModel):
    grade: str | None = None
    version: int | None = Field(default=None, ge=0)
    ok: bool = True


class DuelAnswers(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


class DuelJoin(BaseModel):
    code: str


class CompleteIn(BaseModel):
    token: str = Field(min_length=32, max_length=32)
    answers: list[int] = Field(min_length=1, max_length=4)


class LessonNextIn(BaseModel):
    lesson_id: str = Field("", max_length=64)


class LessonAnswerIn(BaseModel):
    hinted: bool = False
    lesson_id: str = Field(min_length=1, max_length=64)
    step_id: str = Field(min_length=1, max_length=64)
    answer: str | list[str] = Field(max_length=400)


class CertIssueIn(BaseModel):
    level: str = Field(max_length=8)
    name: str = Field("", max_length=80)


class HintIn(BaseModel):
    lesson_id: str
    step_index: int = 0
    stage: int = 1


class CallIn(BaseModel):
    scene: str = Field(max_length=64)
    text: str = Field(default="", max_length=400)
    history: list[dict] = Field(default_factory=list, max_length=8)


class RecordedLine(BaseModel, extra="forbid"):
    role: Literal["assistant", "user"]
    text: str = Field(max_length=240)


class RecordedTurn(BaseModel, extra="forbid"):
    scene: str = Field(min_length=1, max_length=64)
    history: list[RecordedLine] = Field(default_factory=list, max_length=6)


class ChatIn(CallIn):
    focus: Literal["dialogue", "grammar", "words", "writing"] = "dialogue"
    hint_only: bool = False


class CheckoutIn(BaseModel):
    plan: str
    return_to: Literal["bot", "web"] = "bot"


class StarsIn(BaseModel):
    plan: str


class DailyIn(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


AdminUserID = Annotated[int, PathParam(ge=1, le=2147483647)]


class PremiumGrantIn(BaseModel):
    days: int


class AdminIn(BaseModel):
    telegram_id: int
    username: str = ""
    can_invite: bool = False


def _raise(error: ServiceError) -> None:
    raise HTTPException(status_code=error.status, detail=error.detail)


def current_user(
    request: Request,
    session: Session = Depends(get_session),
) -> User:
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else ""
    secret = get_settings().app_secret
    user_id = read_session(token, secret)
    if user_id is None and request.url.path.startswith("/api/partners/"):
        user_id = read_session(token, secret + ":partner-portal")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Нужно войти")
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Нужно войти")
    return user


def _token(user: User) -> str:
    return sign_session(user.id, get_settings().app_secret)


def _cookie_secure() -> bool:
    return get_settings().public_base_url.strip().lower().startswith("https://")


def _set_partner_cookies(response: Response, raw: str, csrf: str) -> None:
    secure = _cookie_secure()
    max_age = int(get_settings().partner_session_days or 14) * 86400
    response.set_cookie("yappo_partner", raw, httponly=True, secure=secure, samesite="lax", max_age=max_age, path="/")
    response.set_cookie("yappo_partner_csrf", csrf, httponly=False, secure=secure, samesite="lax", max_age=max_age, path="/")


def _check_form_csrf(request: Request) -> None:
    cookie = request.cookies.get("yappo_form", "")
    header = request.headers.get("x-csrf-token", "")
    if not cookie or not header or cookie != header:
        raise HTTPException(status_code=403, detail="Обновите страницу и попробуйте ещё раз")


def current_partner(request: Request, session: Session = Depends(get_session)):
    from app.models import Partner
    from app.partner_auth import partner_from_token, session_csrf

    raw = request.cookies.get("yappo_partner", "")
    partner = partner_from_token(session, raw)
    if partner is None:
        raise HTTPException(status_code=401, detail="Нужно войти")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf = request.cookies.get("yappo_partner_csrf", "")
        header = request.headers.get("x-csrf-token", "")
        expected = session_csrf(session, raw)
        if not csrf or not header or csrf != header or csrf != expected:
            raise HTTPException(status_code=403, detail="Сессия устарела. Обновите страницу")
    return partner


def portal_user(request: Request, session: Session = Depends(get_session)) -> User:
    # Never authorize an education or administration endpoint with a partner session.
    auth = request.headers.get("authorization")
    if auth or not request.cookies.get("yappo_partner"):
        return current_user(request=request, session=session)
    partner = current_partner(request, session)
    user = session.get(User, partner.user_id)
    if user is None:
        raise HTTPException(401, "Нужно войти")
    return user


def staff_user(
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> Access:
    access = resolve_admin(session, user.telegram_id or 0)
    if access is None:
        raise HTTPException(status_code=403, detail="Нет доступа")
    return access


async def _configure_bot(app: FastAPI) -> None:
    """Set up delivery separately from optional menu and description updates."""
    settings = get_settings()
    from app.bot import BOT_DESCRIPTION, PUBLIC_COMMANDS, get_bot, get_dispatcher, menu_button

    app.state.webhook_verified = False
    try:
        bot = get_bot()
    except Exception as exc:
        logger.error("bot setup failed (%s)", type(exc).__name__)
        return
    public = settings.public_base_url.strip().rstrip("/")
    if settings.bot_mode == "webhook" and public.startswith("https://"):
        url = f"{public}/webhooks/telegram"
        token = telegram_webhook_token(settings.app_secret, "bot")
        if not token:
            logger.error("telegram webhook left unset: APP_SECRET is missing")
            return
        # Telegram retains the previous subscription when allowed_updates is omitted.
        # Always include messages, callbacks and Stars pre-checkout events.
        required = get_dispatcher().resolve_used_update_types()
        expected_name = settings.bot_username.strip().lstrip("@").lower()
        for delay in (0, 3, 10, 30):
            try:
                await asyncio.sleep(delay)
                identity = await bot.me()
                if expected_name and (identity.username or "").lower() != expected_name:
                    logger.error("learner bot username does not match configuration")
                    return
                await bot.set_webhook(url, secret_token=token, allowed_updates=required, drop_pending_updates=False)
                info = await bot.get_webhook_info()
                # Telegram may omit the field for its standard set of updates.
                if info.url == url and (not info.allowed_updates or set(required) <= set(info.allowed_updates)):
                    app.state.webhook_verified = True
                    logger.info("telegram webhook and learner update types verified")
                    break
                logger.warning("learner webhook URL or subscription did not match")
            except Exception as exc:
                logger.warning("webhook setup failed (%s)", type(exc).__name__)
    try:
        button = menu_button(settings.webapp_url.strip().rstrip("/"))
        if button is not None:
            await bot.set_chat_menu_button(menu_button=button)
        await bot.set_my_commands(PUBLIC_COMMANDS)
        await bot.set_my_description(description=BOT_DESCRIPTION)
        await bot.set_my_short_description(short_description="Язык в Telegram. Поддержка: @vraelstudio")
    except Exception as exc:
        logger.warning("bot menu setup failed (%s)", type(exc).__name__)


_admin_poll: asyncio.Task | None = None


async def _configure_admin_bot(app: FastAPI) -> None:
    """Private admin bot. Webhook when the public URL is https, otherwise polling."""
    global _admin_poll
    app.state.admin_webhook_verified = False
    settings = get_settings()
    if not settings.admin_bot_token or __import__("os").environ.get("YAPPO_TESTING"):
        return
    if settings.admin_bot_token.strip().split(":")[0] in {
        token.strip().split(":")[0] for token in (settings.bot_token, settings.partners_bot_token)
    }:
        logger.error("admin bot requires a separate Telegram identity")
        return
    from app.admin_bot import ADMIN_COMMANDS, get_admin_bot, get_admin_dispatcher, menu_button

    try:
        bot = get_admin_bot()
        required = get_admin_dispatcher().resolve_used_update_types()
        public = settings.public_base_url.strip().rstrip("/")
        if settings.bot_mode == "webhook" and public.startswith("https://"):
            token = telegram_webhook_token(settings.app_secret, "admin")
            if not token:
                logger.error("admin webhook left unset: APP_SECRET is missing")
                return
            url = f"{public}/admin-bot/webhook"
            for delay in (0, 3, 10, 30):
                await asyncio.sleep(delay)
                try:
                    await bot.set_webhook(url, secret_token=token, allowed_updates=required, drop_pending_updates=False)
                    info = await bot.get_webhook_info()
                    if info.url == url and (not info.allowed_updates or set(required) <= set(info.allowed_updates)):
                        app.state.admin_webhook_verified = True
                        logger.info("admin webhook and update types verified")
                        break
                    logger.warning("admin webhook URL or subscription did not match")
                except Exception as exc:
                    logger.warning("admin webhook setup failed (%s)", type(exc).__name__)
            else:
                logger.error("admin webhook could not be verified")
        else:
            await bot.delete_webhook(drop_pending_updates=False)

            async def _poll() -> None:
                try:
                    await get_admin_dispatcher().start_polling(bot, handle_signals=False)
                except Exception as exc:
                    logger.error("admin polling failed (%s)", type(exc).__name__)

            _admin_poll = asyncio.create_task(_poll())
    except Exception as exc:
        logger.error("admin bot setup failed (%s)", type(exc).__name__)
        return

    # A rejected UI change must never prevent message and callback delivery.
    try:
        await bot.set_my_commands(ADMIN_COMMANDS)
    except Exception as exc:
        logger.warning("admin commands setup failed (%s)", type(exc).__name__)
    try:
        button = menu_button()
        if button is not None:
            await bot.set_chat_menu_button(menu_button=button)
    except Exception as exc:
        logger.warning("admin menu setup failed (%s)", type(exc).__name__)


async def _reminder_loop(stop: asyncio.Event) -> None:
    """Send due reminders. The loop starts immediately, so a cold start still catches today's note."""
    from app.bot import dispatch_reminders, get_bot

    settings = get_settings()
    while not stop.is_set():
        if database.SessionLocal is not None and settings.bot_token:
            session = database.SessionLocal()
            try:
                await dispatch_reminders(get_bot(), session)
            except Exception:
                logger.exception("reminder loop")
            finally:
                session.close()
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.reminder_poll_seconds)
        except asyncio.TimeoutError:
            continue


async def _payment_loop(stop: asyncio.Event) -> None:
    """Reconcile fresh pending payments. One uvicorn worker on Render, so this loop is the only one."""
    import os
    from datetime import datetime

    from app.payments import pending_to_reconcile, reconcile_payment

    logger.info("payment reconcile loop started pid=%s", os.getpid())
    while not stop.is_set():
        if database.SessionLocal is not None:
            session = database.SessionLocal()
            try:
                due = pending_to_reconcile(session, datetime.now(timezone.utc).replace(tzinfo=None))
                logger.info("payment reconcile tick pending=%s", len(due))
                for payment in due:
                    try:
                        await reconcile_payment(session, payment, get_settings())
                    except Exception:
                        logger.exception("payment reconcile failed payment_id=%s", payment.payment_id)
                        session.rollback()
            finally:
                session.close()
        try:
            await asyncio.wait_for(stop.wait(), timeout=60)
            return
        except asyncio.TimeoutError:
            continue


async def _premium_reminder_loop(stop: asyncio.Event) -> None:
    """Hourly check for the 3, 2, 1 day notes and the expiry-day note."""
    from datetime import datetime

    from app.bot import send_premium_reminder
    from app.premium_reminders import claim_reminder, due_reminders, release_reminder

    logger.info("premium reminder loop started")
    while not stop.is_set():
        if database.SessionLocal is not None:
            session = database.SessionLocal()
            try:
                now = datetime.now(timezone.utc).replace(tzinfo=None)
                planned = due_reminders(session, now)
                logger.info("premium reminder tick due=%s", len(planned))
                for user, kind, text in planned:
                    if not claim_reminder(session, user, kind):
                        continue
                    outcome = await send_premium_reminder(user, text)
                    if outcome in {"error", "skip"}:
                        release_reminder(session, user, kind)
                    logger.info("premium reminder user=%s kind=%s result=%s", user.id, kind, outcome)
            except Exception:
                logger.exception("premium reminder loop")
                session.rollback()
            finally:
                session.close()
        try:
            await asyncio.wait_for(stop.wait(), timeout=3600)
            return
        except asyncio.TimeoutError:
            continue


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _admin_poll
    settings = get_settings()
    if not settings.demo_mode and settings.app_secret.strip() in {"", "dev-only-change-me", "change-me"}:
        raise RuntimeError("Set APP_SECRET before disabling demo mode")
    init_db()
    stop = asyncio.Event()
    tasks = []
    testing = __import__("os").environ.get("YAPPO_TESTING")
    app.state.webhook_verified = False
    app.state.admin_webhook_verified = False
    app.state.partners_username = None
    app.state.partners_menu_verified = False
    app.state.partners_bot = None
    if settings.partners_bot_token and not testing:
        tasks.append(asyncio.create_task(partners_bot.configure(app, settings)))
    if settings.bot_token and not testing:
        tasks.extend([asyncio.create_task(_configure_bot(app)), asyncio.create_task(_reminder_loop(stop))])
    if not testing:
        tasks.extend([asyncio.create_task(_configure_admin_bot(app)), asyncio.create_task(_payment_loop(stop)),
                      asyncio.create_task(_premium_reminder_loop(stop))])
    try:
        async with voice_pool() as client:
            yield {"voice_http": client}
    finally:
        stop.set()
        if _admin_poll:
            tasks.append(_admin_poll)
            _admin_poll = None
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if app.state.partners_bot is not None:
            await app.state.partners_bot.session.close()


def _allowed_origins(settings) -> list[str]:
    from urllib.parse import urlparse

    origins = [
        "https://web.telegram.org",
        "https://webk.telegram.org",
        "https://webz.telegram.org",
    ]
    parsed = urlparse((settings.webapp_url or "").strip())
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in origins:
            origins.append(origin)
    return origins


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Yappo",
        lifespan=lifespan,
        docs_url="/docs" if settings.expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.expose_docs else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_allowed_origins(settings),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_metrics(request: Request, call_next):
        from time import perf_counter
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
                response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response
        finally:
            elapsed = round((perf_counter() - started) * 1000)
            if status >= 500 or elapsed >= 1000:
                logger.warning(json.dumps({"event": "request", "status": status, "ms": elapsed,
                                           "route": getattr(request.scope.get("route"), "path", "unknown")}))

    @app.get("/health")
    def health():
        return {"ok": True, "service": "yappo"}

    @app.get("/ready")
    def readiness(session: Session = Depends(get_session)):
        from sqlalchemy.exc import SQLAlchemyError
        try:
            session.execute(select(User.id, User.private_profile, User.acquisition_source).limit(1))
        except SQLAlchemyError:
            raise HTTPException(503, "Хранилище временно недоступно") from None
        if settings.static_dir and not (Path(settings.static_dir) / "index.html").is_file():
            raise HTTPException(503, "Клиент ещё не собран")
        revision = os.getenv("RENDER_GIT_COMMIT", "")
        return {"ok": True, "release": revision[:12] if re.fullmatch(r"[a-f0-9]{40}", revision) else "",
                "webhook_verified": getattr(app.state, "webhook_verified", False),
                "admin_webhook_verified": getattr(app.state, "admin_webhook_verified", False),
                "partner_email_verification_required": settings.partner_require_verified_email}

    def allow_private_voice(request: Request, user_id: int) -> bool:
        from app import ratelimit
        ip = ratelimit.client_ip(request)
        return all(ratelimit.limiter.allow(key, ratelimit.TTS_NEW_PER_MINUTE, 60)
                   for key in (f"tts-new:{ip}", f"tts-new-user:{user_id}"))

    @app.post("/api/tts")
    async def stream_call_audio(request: Request, body: CallAudioIn, user: User = Depends(current_user),
                                session: Session = Depends(get_session)):
        from app import ratelimit
        from app.llm import _clean
        from app.tts import call_audio

        clean = _clean(" ".join(body.text.split()))
        if not clean:
            raise HTTPException(400, "Пустая фраза")
        if not allow_private_voice(request, user.id):
            raise ratelimit.too_many(ratelimit.TOO_MANY_TTS)
        # Audio does not need a database connection while it streams.
        session.rollback()
        return StreamingResponse(call_audio(clean, body.lang, body.voice), media_type="audio/mpeg",
                                 headers={"Cache-Control": "private, no-store", "X-Accel-Buffering": "no"})

    @app.get("/api/tts")
    async def tts_audio(request: Request, text: str = "", lang: str = "en", voice: VoiceProfile = "female"):
        from app import ratelimit
        from app.tts import audio_ready, ensure_audio

        ip = ratelimit.client_ip(request)
        user_id = ratelimit.session_user_id(request)
        if not ratelimit.limiter.allow(f"tts:{ip}", ratelimit.TTS_PER_MINUTE, 60):
            raise ratelimit.too_many(ratelimit.TOO_MANY_TTS)
        if user_id is not None and not ratelimit.limiter.allow(f"tts-user:{user_id}", ratelimit.TTS_PER_MINUTE, 60):
            raise ratelimit.too_many(ratelimit.TOO_MANY_TTS)
        clean = " ".join((text or "").split())
        if not clean:
            raise HTTPException(status_code=400, detail="Пустая фраза")
        if not audio_ready(clean, lang, voice):
            if not ratelimit.limiter.allow(f"tts-new:{ip}", ratelimit.TTS_NEW_PER_MINUTE, 60):
                raise ratelimit.too_many(ratelimit.TOO_MANY_TTS)
            if user_id is not None and not ratelimit.limiter.allow(
                f"tts-new-user:{user_id}", ratelimit.TTS_NEW_PER_MINUTE, 60
            ):
                raise ratelimit.too_many(ratelimit.TOO_MANY_TTS)
        try:
            path = await ensure_audio(clean, lang, voice)
        except Exception as error:
            logger.info("tts unavailable: %s", type(error).__name__)
            raise HTTPException(status_code=503, detail="Озвучка недоступна") from error
        return FileResponse(
            path,
            media_type="audio/mpeg",
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    @app.api_route("/support", methods=["GET", "HEAD"], include_in_schema=False)
    def support_redirect():
        return RedirectResponse("https://t.me/vraelstudio", status_code=307)

    @app.get("/api/public")
    def public():
        return public_payload()

    @app.post("/api/auth/telegram")
    def auth_telegram(body: TelegramAuthIn, session: Session = Depends(get_session)):
        parsed = verify_telegram_init_data(body.init_data, settings.bot_token)
        if not parsed or not parsed["user"].get("id"):
            raise HTTPException(status_code=401, detail="Не удалось проверить Telegram")
        tg = parsed["user"]
        try:
            user, joined = get_or_create_user(
                session,
                int(tg["id"]),
                tg.get("username") or "",
                tg.get("first_name") or "",
                parsed.get("start_param") or "",
            )
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"token": _token(user), "referral_joined": joined, "user": serialize_user(session, user)}

    @app.post("/api/auth/admin")
    def auth_admin(body: TelegramAuthIn, session: Session = Depends(get_session)):
        """Mini App opened from the admin bot. initData may be signed by either bot."""
        from app.admin_service import resolve_admin

        live = get_settings()
        parsed = None
        for token in ((live.admin_bot_token or "").strip(), (live.bot_token or "").strip()):
            if not token:
                continue
            candidate = verify_telegram_init_data(body.init_data, token)
            if candidate and (candidate.get("user") or {}).get("id"):
                parsed = candidate
                break
        if parsed is None:
            raise HTTPException(status_code=401, detail="Не удалось проверить Telegram")
        tg = parsed["user"]
        if resolve_admin(session, int(tg["id"])) is None:
            raise HTTPException(status_code=403, detail="Нет доступа")
        try:
            user, joined = get_or_create_user(
                session,
                int(tg["id"]),
                tg.get("username") or "",
                tg.get("first_name") or "",
                "",
            )
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"token": _token(user), "referral_joined": joined, "user": serialize_user(session, user)}

    @app.post("/api/auth/demo")
    def auth_demo(body: DemoAuthIn, request: Request, session: Session = Depends(get_session)):
        from app import ratelimit

        if not ratelimit.limiter.allow(f"demo:{ratelimit.client_ip(request)}", ratelimit.DEMO_PER_MINUTE, 60):
            raise ratelimit.too_many(ratelimit.TOO_MANY_DEMO)
        if not settings.demo_mode and not settings.public_demo:
            raise HTTPException(status_code=404, detail="Демо-вход выключен")
        try:
            telegram_id = demo_telegram_id(body.device_id)
            user, joined = get_or_create_user(session, telegram_id, "", "Ученик", body.start_param)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"token": _token(user), "referral_joined": joined, "user": serialize_user(session, user)}

    @app.post("/api/auth/register")
    def auth_register(body: AccountIn, request: Request, session: Session = Depends(get_session)):
        from app import ratelimit

        if not ratelimit.limiter.allow(f"register:{ratelimit.client_ip(request)}", ratelimit.REGISTER_PER_HOUR, 3600):
            raise ratelimit.too_many(ratelimit.TOO_MANY_REGISTER)
        try:
            user = register_account(session, body.email, body.password, body.name)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"token": _token(user), "user": serialize_user(session, user)}

    @app.post("/api/auth/login")
    def auth_login(body: LoginIn, request: Request, session: Session = Depends(get_session)):
        from app import ratelimit

        email = (body.email or "").strip().lower()
        ip = ratelimit.client_ip(request)
        if ratelimit.limiter.login_blocked(email) or not ratelimit.limiter.allow(
            f"login:{ip}", ratelimit.LOGIN_PER_MINUTE, 60
        ):
            raise ratelimit.too_many(ratelimit.TOO_MANY_LOGIN)
        try:
            user = login_account(session, body.email, body.password)
            session.commit()
        except ServiceError as error:
            if error.status == 401:
                ratelimit.limiter.login_fail(email)
                if ratelimit.limiter.login_blocked(email):
                    raise ratelimit.too_many(ratelimit.TOO_MANY_LOGIN) from None
            _raise(error)
        ratelimit.limiter.login_ok(email)
        return {"token": _token(user), "user": serialize_user(session, user)}

    @app.post("/api/auth/link")
    def auth_link(body: AccountIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            link_account(session, user, body.email, body.password)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return serialize_user(session, user)

    @app.get("/api/placement/english")
    def english_questions():
        return {"questions": english_placement.questions()}

    @app.post("/api/placement/english")
    def english_recommendation(body: PlacementIn):
        try:
            return english_placement.recommend(body.answers)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.get("/api/placement")
    def placement_get():
        return {"questions": placement_questions()}

    @app.post("/api/placement")
    def placement_post(body: PlacementIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        result = grade_placement(body.answers)
        user = locked_row(session, User, User.id == user.id)
        user.placement_level = result["level"]
        if user.language == "en":
            course_pace.save(session, user, course_pace.initial(user))
        session.commit()
        return result

    @app.post("/api/trial")
    def trial(user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            start_trial(session, user)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return serialize_user(session, user)

    @app.get("/api/certificate")
    def certificate(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return certificate_payload(session, user)

    @app.get("/api/level")
    def level_get(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.adaptive import next_lesson_meta, rating_payload

        from app.adaptive_practice import _english
        try:
            _english(session, user)
        except ServiceError as error:
            _raise(error)
        payload = rating_payload(session, user)
        payload["next"] = next_lesson_meta(session, user)
        session.commit()
        return payload

    @app.post("/api/lesson/next")
    def lesson_next(body: LessonNextIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.adaptive_practice import next_practice
        try:
            return next_practice(session, user)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/lesson/answer")
    def lesson_answer(body: LessonAnswerIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.adaptive_practice import grade
        try:
            return grade(session, user, body.lesson_id, body.step_id, body.answer, body.hinted)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/certificates")
    def certificates_list(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.cefr_certs import list_certificates

        payload = list_certificates(session, user)
        session.commit()
        return payload

    @app.post("/api/certificates/issue")
    def certificates_issue(body: CertIssueIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.cefr_certs import issue_certificate

        try:
            from app.adaptive_practice import _english
            _english(session, user)
            payload = issue_certificate(session, user, body.level, body.name)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return payload

    @app.get("/api/certificates/{code_or_id}")
    def certificates_verify(code_or_id: str, session: Session = Depends(get_session)):
        from app.cefr_certs import verify_certificate

        try:
            return verify_certificate(session, code_or_id)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/chest")
    def chest_get(user: User = Depends(current_user)):
        return chest_status(user)

    @app.post("/api/chest")
    def chest_open(user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            result = open_chest(session, user)
            session.commit()
        except ServiceError as error:
            _raise(error)
        result["user"] = serialize_user(session, user)
        return result

    @app.get("/api/duels/questions")
    def duel_rounds(user: User = Depends(current_user)):
        return {"questions": duel_questions(user.language)}

    @app.post("/api/duels")
    def duel_open(user: User = Depends(current_user), session: Session = Depends(get_session)):
        row = create_duel(session, user)
        session.commit()
        return {"code": row.code, "questions": duel_questions(user.language)}

    @app.post("/api/duels/join")
    def duel_join(body: DuelJoin, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            row = join_duel(session, user, body.code)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"code": row.code, "questions": duel_questions(user.language)}

    @app.post("/api/duels/{code}/answers")
    def duel_answers(code: str, body: DuelAnswers, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            result = submit_duel(session, user, code, body.answers)
            session.commit()
        except ServiceError as error:
            _raise(error)
        result["user"] = serialize_user(session, user)
        return result

    @app.post("/api/duels/shadow")
    def duel_shadow(body: DuelAnswers, user: User = Depends(current_user), session: Session = Depends(get_session)):
        result = shadow_duel(session, user, body.answers)
        session.commit()
        result["user"] = serialize_user(session, user)
        return result

    @app.get("/api/league")
    def league(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return league_payload(session, user)

    @app.get("/api/words")
    def words(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return {"words": due_words(session, user)}

    @app.post("/api/words")
    def words_save(body: WordIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            card = save_word(session, user, body.front, body.back, keep_existing=body.keep_existing)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return card

    @app.post("/api/words/{card_id}/grade")
    def words_grade(
        card_id: int,
        body: WordGradeIn,
        user: User = Depends(current_user),
        session: Session = Depends(get_session),
    ):
        try:
            card = grade_word(session, user, card_id, body.ok, grade=body.grade, version=body.version)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return card

    @app.get("/api/shop")
    def shop(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return shop_payload(session, user)

    @app.post("/api/shop/buy")
    def shop_buy(body: ShopIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            user = locked_row(session, User, User.id == user.id)
            payload = buy_item(session, user, body.item_id)
            session.commit()
        except ServiceError as error:
            _raise(error)
        payload["user"] = serialize_user(session, user)
        return payload

    @app.post("/api/shop/boost")
    def shop_boost(body: ShopIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            user = locked_row(session, User, User.id == user.id)
            payload = buy_boost(session, user, body.item_id)
            session.commit()
        except ServiceError as error:
            _raise(error)
        payload["user"] = serialize_user(session, user)
        return payload

    @app.post("/api/shop/equip")
    def shop_equip(body: ShopIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            user = locked_row(session, User, User.id == user.id)
            payload = equip_item(session, user, body.item_id)
            session.commit()
        except ServiceError as error:
            _raise(error)
        payload["user"] = serialize_user(session, user)
        return payload

    @app.post("/api/shop/unequip")
    def shop_unequip(body: SlotIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            user = locked_row(session, User, User.id == user.id)
            payload = unequip_slot(session, user, body.slot)
            session.commit()
        except ServiceError as error:
            _raise(error)
        payload["user"] = serialize_user(session, user)
        return payload

    @app.post("/api/shop/sets/{set_id}/claim")
    def shop_claim_set(set_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            user = locked_row(session, User, User.id == user.id)
            payload = claim_set(session, user, set_id)
            session.commit()
        except ServiceError as error:
            _raise(error)
        payload["user"] = serialize_user(session, user)
        return payload

    @app.get("/api/me")
    def me(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.services import grant_weekly_freeze

        if grant_weekly_freeze(user):
            session.commit()
        payload = serialize_user(session, user)
        session.commit()
        return payload

    @app.post("/api/onboarding")
    def onboarding(body: ProfileIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            _apply_profile(user, body.model_dump(), require=True, session=session)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return serialize_user(session, user)

    @app.patch("/api/settings")
    def settings_patch(body: ProfileIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            _apply_profile(user, body.model_dump(exclude_unset=True), require=False, session=session)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return serialize_user(session, user)

    @app.patch("/api/course/pace")
    def set_course_pace(body: CoursePaceIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        user = locked_row(session, User, User.id == user.id)
        if not user.onboarded or user.language != "en":
            raise HTTPException(400, detail="Эта настройка доступна в курсе английского.")
        track = course_pace.Track(body.band, "chosen")
        course_pace.save(session, user, track)
        session.commit()
        return track.public()

    @app.get("/api/path")
    def path(user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return path_payload(session, user)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/hints")
    def hints(body: HintIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return spend_hint(session, user, body.lesson_id, body.step_index, body.stage)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/speech", dependencies=[Depends(use_voice_pool)])
    async def speech(
        request: Request,
        audio: UploadFile = File(...),
        lang: str = Form(""),
        mode: Literal["lesson", "call"] = Form("lesson"),
        turn: str | None = Form(None, max_length=12000),
        reply_voice: VoiceProfile | None = Form(None),
        reply_accent: Literal["en-GB", "en-US"] = Form("en-GB"),
        user: User = Depends(current_user),
        session: Session = Depends(get_session),
    ):
        from app.ratelimit import limiter
        if not user.onboarded or not user.consent_voice_at:
            raise HTTPException(403, "Для записи нужно согласие на обработку голоса")
        if not limiter.allow(f"speech:{user.id}", 20, 60):
            raise HTTPException(429, "Слишком много записей. Подожди минуту.")
        context = None
        language = user.language
        learner_id = user.id
        if turn is not None:
            if mode != "call":
                raise HTTPException(400, "Для урока нельзя отправлять контекст звонка")
            try:
                context = RecordedTurn.model_validate_json(turn)
            except ValidationError:
                raise HTTPException(400, "Не удалось прочитать контекст звонка") from None
            if not language or call_scene(language, context.scene) is None:
                raise HTTPException(404, "Нет такой сцены")
        # Release the read transaction while the external recognizer runs.
        session.rollback()
        raw = await audio.read(4_000_001)
        if len(raw) < 200 or len(raw) > 4_000_000:
            raise HTTPException(status_code=400, detail="Запись слишком короткая или длинная")
        try:
            mime = audio_mime(audio.content_type or "", audio.filename or "", raw)
            filename = "phrase." + mime.split("/")[-1]
            tag = lang[:16] if speech_language(lang[:16]) else language
            text = await asyncio.wait_for(transcribe(raw, filename, mime, tag), timeout=9 if mode == "call" else 12)
        except asyncio.TimeoutError:
            raise HTTPException(504, "Распознавание заняло слишком много времени. Ответь текстом.")
        except ServiceError as error:
            _raise(error)
        if context is not None and text.strip():
            if await request.is_disconnected():
                return Response(status_code=204)
            try:
                result = await voice_turn(
                    session, user, scene=context.scene, text=text,
                    history=[line.model_dump() for line in context.history],
                    recorded_language=language,
                )
            except ServiceError as error:
                # Let the learner keep the transcript without retrying the recording.
                return JSONResponse({"text": text, "detail": error.detail}, status_code=error.status,
                                    headers={"Cache-Control": "no-store"})
            payload = {"text": text, "turn": result}
            if reply_voice and "application/x-yappo-turn" in request.headers.get("accept", ""):
                from app.llm import _clean
                from app.tts import call_audio

                # Opt-in framing: one UTF-8 JSON line followed by raw MP3 frames.
                # Never reload the account or hold a DB session while streaming.
                session.rollback()
                clean = _clean(" ".join(result["reply"].split()))
                tag = reply_accent if language == "en" else language
                voiced = bool(clean) and allow_private_voice(request, learner_id)

                async def reply_stream():
                    yield (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
                    if voiced:
                        async for chunk in call_audio(clean, tag, reply_voice):
                            yield chunk

                return StreamingResponse(reply_stream(), media_type="application/x-yappo-turn",
                                         headers={"Cache-Control": "private, no-store, no-transform",
                                                  "X-Accel-Buffering": "no", "X-Content-Type-Options": "nosniff"})
            return payload
        return {"text": text}

    @app.post("/api/study/{node_id}/check")
    def begin_check(node_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return checkpoints.begin(session, user, node_id)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/lessons/{lesson_id}/formats")
    def preview_lesson(lesson_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return lesson_formats(session, user, lesson_id)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/lessons/{lesson_id}")
    def lesson(lesson_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return lesson_payload(session, user, lesson_id)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/lessons/{lesson_id}/complete")
    def lesson_complete(
        lesson_id: str,
        body: CompleteIn,
        user: User = Depends(current_user),
        session: Session = Depends(get_session),
    ):
        try:
            return checkpoints.submit(session, user, lesson_id, "lesson", body.token, body.answers)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/stories/{story_id}")
    def story(story_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return story_payload(session, user, story_id)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/stories/{story_id}/complete")
    def story_complete(story_id: str, body: CompleteIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return checkpoints.submit(session, user, story_id, "story", body.token, body.answers)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/quests")
    def quests(user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return quests_payload(session, user)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/scenes")
    def scenes(user: User = Depends(current_user)):
        if not user.language:
            raise HTTPException(status_code=400, detail="Сначала выбери язык")
        from app.llm import local_conversation_only
        items = scenes_for(user.language)
        if local_conversation_only(get_settings(), kids_mode=user.kids_mode, age_band=user.age_band):
            for item in items:
                if item["id"] == "free":
                    item["local_only"] = True
        return {"scenes": items}

    @app.post("/api/call", dependencies=[Depends(use_voice_pool)])
    async def call(body: CallIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return await voice_turn(session, user, scene=body.scene, text=body.text, history=body.history)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/chat")
    async def chat(body: ChatIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return await send_chat(
                session,
                user,
                scene=body.scene,
                text=body.text,
                history=body.history,
                hint_only=body.hint_only,
                focus=body.focus,
            )
        except ServiceError as error:
            _raise(error)

    @app.get("/api/leaderboard")
    def board(scope: str = "friends", user: User = Depends(current_user), session: Session = Depends(get_session)):
        return leaderboard(session, user, scope)

    @app.get("/api/referrals")
    def referrals(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return referrals_payload(session, user)

    class MemoryIn(BaseModel):
        moves: int
        seconds: int
        pairs: int = 6

    class DialogueIn(BaseModel):
        scene_id: str
        picks: list[str] = Field(default_factory=list)

    @app.get("/api/games")
    def games(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return list_games(session, user)

    @app.get("/api/games/leaderboard")
    def games_leaderboard(user: User = Depends(current_user), session: Session = Depends(get_session)):
        return review_leaderboard(session, user)

    @app.post("/api/games/{game_id}/start")
    def games_start(game_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return start_round(session, user, game_id)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/games/{game_id}/finish")
    def games_finish(game_id: str, body: GameFinishIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return finish_round(session, user, game_id, body.round_id, body.answers, body.elapsed_ms)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/games/memory")
    def games_memory(body: MemoryIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return finish_memory(session, user, body.moves, body.seconds, body.pairs)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/games/dialogue/{scene_id}")
    def games_dialogue_get(scene_id: str, user: User = Depends(current_user)):
        try:
            return scene_script(user, scene_id)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/games/dialogue")
    def games_dialogue_post(body: DialogueIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return finish_dialogue(session, user, body.scene_id, body.picks)
        except ServiceError as error:
            _raise(error)

    class SyncIn(BaseModel):
        order_id: str = ""

    @app.post("/api/billing/sync")
    async def billing_sync(body: SyncIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        return await sync_checkout(session, user, body.order_id)

    class MistakeIn(BaseModel):
        phrase: str = ""
        translation: str = ""
        ok: bool = True

    class GiftIn(BaseModel):
        code: str = ""

    @app.get("/api/pet")
    def pet_get(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import pet_view
        from app.reminders import local_today

        payload = pet_view(user, local_today(user.timezone, datetime.now(timezone.utc)))
        session.commit()
        # Keep the flat fields for older Mini App clients.
        return {**payload, "pet": payload, "user": serialize_user(session, user)}

    class PetFeedIn(BaseModel):
        expected_crackers: StrictInt = Field(ge=1)

    @app.post("/api/pet/feed")
    def pet_feed(body: PetFeedIn | None = None, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import feed_pet
        from app.reminders import local_today

        # A second tap or another window can still be showing the old balance.
        # Refuse stale views. Older clients omit the body.
        user = locked_row(session, User, User.id == user.id)
        if body is not None and user.crackers != body.expected_crackers:
            raise HTTPException(409, "Число крекеров изменилось. Обнови данные.")
        try:
            pet = feed_pet(user, local_today(user.timezone, datetime.now(timezone.utc)))
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"pet": pet, "user": serialize_user(session, user)}

    # Older Mini Apps use a bodyless POST for both operations.
    class ShieldOffer(BaseModel):
        day: str = Field(max_length=10)
        expected_cost: StrictInt

    class RescueAnswers(BaseModel):
        lesson_id: str = Field(max_length=64)
        answers: list[StrictInt] = Field(min_length=4, max_length=4)
        first: list[StrictInt] = Field(min_length=4, max_length=4)

    @app.get("/api/shield")
    def shield_get(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import rescue_steps, shield_snapshot

        shield = shield_snapshot(session, user, datetime.now(timezone.utc))
        return {
            "shield": shield,
            "lesson": rescue_steps(user.language or "en", day=shield["day"], user_id=user.id),
        }

    @app.post("/api/shield")
    def shield_buy(body: ShieldOffer | None = None, user: User = Depends(current_user),
                   session: Session = Depends(get_session)):
        from app.engagement import buy_shield

        try:
            result = buy_shield(session, user, **(body.model_dump() if body else {}))
        except ServiceError as error:
            _raise(error)
        result["user"] = serialize_user(session, user)
        return result

    @app.post("/api/rescue/complete")
    def rescue_complete(body: RescueAnswers | None = None, user: User = Depends(current_user),
                        session: Session = Depends(get_session)):
        from app.clock import naive_utc
        from app.engagement import check_rescue, grant_cracker, in_rescue_window
        from app.reminders import local_today
        from app.services import _add_xp, _mark_studied

        user = locked_row(session, User, User.id == user.id)
        now = datetime.now(timezone.utc)
        today = local_today(user.timezone, now)
        if user.last_study_date == today:
            return {"user": serialize_user(session, user), "saved": True, "xp": 0}
        if not in_rescue_window(user, now):
            _raise(ServiceError(400, "Короткий урок доступен с 21:00 до полуночи по твоему времени."))
        try:
            missed = check_rescue(session, user, today, **body.model_dump()) if body else 0
        except ServiceError as error:
            _raise(error)
        _mark_studied(user, naive_utc(now), today)
        _add_xp(session, user, 8, "rescue", naive_utc(now))
        grant_cracker(user, today)
        session.commit()
        return {"user": serialize_user(session, user), "saved": True, "xp": 8, "missed": missed}

    @app.get("/api/mistakes")
    def mistakes_get(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import mistake_tray

        return {"items": mistake_tray(session, user, 8)}

    @app.post("/api/mistakes")
    def mistakes_post(body: MistakeIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import note_mistake

        if body.phrase and body.ok is False:
            note_mistake(session, user, body.phrase, body.translation)
        return {"ok": True}

    @app.post("/api/mistakes/grade")
    def mistakes_grade(body: MistakeIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import grade_mistake

        grade_mistake(session, user, body.phrase, body.ok)
        return {"ok": True}

    @app.get("/api/subscription")
    def subscription_get(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import subscription_view

        return subscription_view(session, user)

    @app.get("/api/gifts")
    def gifts_mine(order_id: str = "", user: User = Depends(current_user), session: Session = Depends(get_session)):
        query = select(Payment).where(Payment.user_id == user.id, Payment.plan == "gift")
        if order_id:
            query = query.where(Payment.order_id == order_id)
        row = session.scalar(query.order_by(Payment.id.desc()))
        settings = get_settings()
        username = (settings.bot_username or "YappoLang_Bot").lstrip("@")
        code = row.gift_code if row and row.status == "paid" else ""
        return {
            "status": row.status if row else "",
            "code": code,
            "claimed": bool(row and row.gift_claimed_by),
            "link": f"https://t.me/{username}?startapp=gift_{code}" if code else "",
        }

    @app.post("/api/gifts/claim")
    def gifts_claim(body: GiftIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.engagement import claim_gift

        try:
            return claim_gift(session, user, body.code)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/billing/checkout")
    async def checkout(body: CheckoutIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        try:
            return await start_checkout(session, user, body.plan, web_return=body.return_to == "web")
        except ServiceError as error:
            _raise(error)

    @app.get("/api/payments/stars/prices")
    def stars_price_list():
        from app.stars import stars_prices

        return stars_prices()

    @app.post("/api/payments/stars/invoice")
    async def stars_invoice(body: StarsIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.stars import create_stars_invoice

        try:
            link, order_id = await create_stars_invoice(session, user, body.plan)
        except ServiceError as error:
            _raise(error)
        return {"invoice_link": link, "order_id": order_id}

    @app.post("/api/trip")
    def london(body: TripIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.studio import trip
        try:
            return trip(session, user, **body.model_dump())
        except ServiceError as error:
            _raise(error)

    @app.get("/api/journal")
    def weekly_journal(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.studio import journal
        return journal(session, user)

    @app.get("/api/daily")
    def daily_get(user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.daily import daily_payload

        try:
            return daily_payload(user, session=session)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/daily/complete")
    def daily_complete(body: DailyIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.daily import finish_daily

        try:
            return finish_daily(session, user, body.answers)
        except ServiceError as error:
            _raise(error)

    @app.post("/webhooks/rollypay")
    async def rollypay_webhook(request: Request, session: Session = Depends(get_session)):
        raw = await request.body()
        timestamp = request.headers.get("x-timestamp", "")
        signature = request.headers.get("x-signature", "")
        secret = settings.rollypay_signing_secret
        if not secret or not verify_rollypay_signature(raw, timestamp, signature, secret):
            raise HTTPException(status_code=403, detail="Invalid signature")
        if not signature_is_fresh(timestamp, max_age=settings.webhook_max_age_seconds):
            raise HTTPException(status_code=403, detail="Stale timestamp")
        try:
            event = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="Bad JSON") from exc
        if not isinstance(event, dict):
            raise HTTPException(status_code=400, detail="Bad JSON")
        order_id = str(event.get("order_id") or "")
        existing = session.scalar(select(Payment).where(Payment.order_id == order_id)) if order_id else None
        was_applied = bool(existing and existing.premium_applied)
        status = apply_payment_event(session, event)
        if status in {"ok", "duplicate", "ignored"}:
            session.commit()
            if status == "ok" and str(event.get("event_type") or "") == "payment.paid" and not was_applied and existing is not None:
                owner = session.get(User, existing.user_id)
                if owner is not None and existing.plan != "gift":
                    from app.bot import notify_premium_activated

                    await notify_premium_activated(owner)
            return {"ok": True, "status": status}
        session.rollback()
        if status == "unknown_order":
            raise HTTPException(status_code=404, detail=status)
        raise HTTPException(status_code=400, detail=status)

    app.add_api_route(partners_bot.PATH, partners_bot.receive, methods=["POST"])
    app.add_api_route(partners_bot.LEGACY_PATH, partners_bot.receive, methods=["POST"], include_in_schema=False)

    @app.post("/webhooks/telegram")
    async def telegram_webhook(request: Request):
        if not settings.bot_token:
            raise HTTPException(status_code=503, detail="BOT_TOKEN не задан")
        if not telegram_webhook_ok(
            request.headers.get("x-telegram-bot-api-secret-token"),
            telegram_webhook_token(settings.app_secret, "bot"),
        ):
            raise HTTPException(status_code=403, detail="Invalid webhook")
        from aiogram.types import Update

        from app.bot import get_bot, get_dispatcher

        data = await request.json()
        message = data.get("message") or {}
        refunded = message.get("refunded_payment")
        if isinstance(refunded, dict):
            from app.stars import apply_stars_refund

            # Telegram may author the service message as the bot. Only the
            # private chat identifies the customer for this invoice.
            chat = message.get("chat") or {}
            payer = chat.get("id")
            if chat.get("type") != "private" or type(payer) is not int or payer <= 0:
                return {"ok": True}
            try:
                with database.SessionLocal() as refund_session:
                    result = apply_stars_refund(
                        refund_session, charge_id=str(refunded.get("telegram_payment_charge_id") or ""),
                        telegram_id=payer, receipt=refunded,
                    )
            except Exception as exc:
                logger.error("stars refund unavailable (%s)", type(exc).__name__)
                raise HTTPException(503, "Refund processing unavailable") from None
            if result not in {"ok", "duplicate"}:
                logger.warning("stars refund did not match invoice")
            return {"ok": True}
        bot = get_bot()
        update = Update.model_validate(data, context={"bot": bot})
        from app.stars import bind_raw_update

        with bind_raw_update(data):
            await get_dispatcher().feed_update(bot, update)
        return {"ok": True}

    @app.get("/api/admin/stats")
    def admin_stats_route(access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        return admin_stats(session)

    @app.get("/api/admin/stats/days")
    def admin_stats_days(access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        from app.admin_service import signups_by_day

        return {"days": signups_by_day(session), "channel": get_settings().yappo_channel or "@yappolang"}

    @app.post("/api/admin/channel/preview")
    async def admin_channel_preview(
        text: str = Form(""),
        photo: UploadFile | None = File(None),
        access: Access = Depends(staff_user),
        session: Session = Depends(get_session),
    ):
        from app.admin_channel import deliver_post

        raw = await photo.read() if photo is not None else None
        try:
            return await deliver_post(
                session,
                telegram_id=access.telegram_id,
                text=text,
                photo=raw,
                filename=photo.filename if photo else "",
                preview=True,
            )
        except ServiceError as error:
            _raise(error)

    @app.post("/api/admin/channel/publish")
    async def admin_channel_publish(
        text: str = Form(""),
        photo: UploadFile | None = File(None),
        access: Access = Depends(staff_user),
        session: Session = Depends(get_session),
    ):
        from app.admin_channel import deliver_post

        raw = await photo.read() if photo is not None else None
        try:
            return await deliver_post(
                session,
                telegram_id=access.telegram_id,
                text=text,
                photo=raw,
                filename=photo.filename if photo else "",
                preview=False,
            )
        except ServiceError as error:
            _raise(error)

    @app.post("/api/admin/directory")
    def admin_directory(body: DirectoryIn, access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        try:
            return directory(session, access, body)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/admin/users")
    def admin_users(q: str = "", access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        return {"users": [user_card(session, user) for user in search_users(session, q)]}

    @app.get("/api/admin/users/{user_id}")
    def admin_user(user_id: AdminUserID, access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        user = session.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        return user_card(session, user, detailed=access.is_owner)

    @app.post("/api/admin/users/{user_id}/premium")
    def admin_premium(
        user_id: AdminUserID,
        body: PremiumGrantIn,
        access: Access = Depends(staff_user),
        session: Session = Depends(get_session),
    ):
        user = session.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        try:
            grant_premium(session, user, body.days, access)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return user_card(session, user, detailed=access.is_owner)

    @app.delete("/api/admin/users/{user_id}")
    def admin_delete_user(user_id: AdminUserID, access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        try:
            delete_user(session, access, user_id)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"ok": True}

    @app.get("/api/admin/subscriptions")
    def admin_subs(access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        return {"subscriptions": list_subscriptions(session)}

    @app.get("/api/admin/payments")
    def admin_payments(access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        return {"payments": list_payments(session)}

    @app.get("/api/admin/admins")
    def admin_list(access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        return {"admins": list_admins(session)}

    @app.post("/api/admin/admins")
    def admin_add(body: AdminIn, access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        try:
            row = add_admin(session, access, body.telegram_id, body.username, body.can_invite)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"telegram_id": row.telegram_id, "can_invite": bool(row.can_invite)}

    @app.delete("/api/admin/admins/{telegram_id}")
    def admin_remove(telegram_id: int, access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        try:
            remove_admin(session, access, telegram_id)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"ok": True}

    @app.post("/api/admin/admins/{telegram_id}/invite")
    def admin_invite(telegram_id: int, access: Access = Depends(staff_user), session: Session = Depends(get_session)):
        try:
            row = set_can_invite(session, access, telegram_id, True)
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"telegram_id": row.telegram_id, "can_invite": bool(row.can_invite)}

    @app.post("/admin-bot/webhook")
    async def admin_webhook(request: Request):
        live = get_settings()
        if not live.admin_bot_token:
            raise HTTPException(status_code=503, detail="ADMIN_BOT_TOKEN не задан")
        if not telegram_webhook_ok(
            request.headers.get("x-telegram-bot-api-secret-token"),
            telegram_webhook_token(live.app_secret, "admin"),
        ):
            raise HTTPException(status_code=403, detail="Invalid webhook")
        try:
            payload = await request.json()
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="Bad JSON") from exc
        from aiogram.types import Update

        from app.admin_bot import get_admin_bot, get_admin_dispatcher

        bot = get_admin_bot()
        update = Update.model_validate(payload, context={"bot": bot})
        await get_admin_dispatcher().feed_update(bot, update)
        return {"ok": True}

    # FastAPI's default 422 response echoes invalid input (sometimes the
    # entire form, including credentials). Never echo partner form contents.
    from fastapi.exception_handlers import request_validation_exception_handler
    from fastapi.exceptions import RequestValidationError

    @app.exception_handler(RequestValidationError)
    async def validation_errors(request: Request, error: RequestValidationError):
        if request.url.path.startswith("/api/partners/"):
            return JSONResponse(status_code=422, content={"detail": "Проверьте поля формы"})
        return await request_validation_exception_handler(request, error)

    class PartnerApplyIn(BaseModel):
        channel: str = Field(max_length=128)
        channel_url: str = Field("", max_length=160)
        promotion: str = Field("", max_length=300)
        audience: StrictInt = Field(0, ge=0, le=1_000_000_000)
        # A reapplication can reuse existing credentials. New applications
        # require both fields in the shared service regardless of auth path.
        email: str = Field("", max_length=255)
        password: str = Field("", max_length=128, repr=False)
        phone: str = Field("", max_length=32)

    def verification_partner(user: User = Depends(portal_user), session: Session = Depends(get_session)):
        from app.models import Partner

        partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
        if partner is None:
            raise HTTPException(403, "Кабинет не найден")
        return partner

    class PartnerLinkIn(BaseModel):
        title: str = ""

    class PartnerPayIn(BaseModel):
        method: str
        requisites: str

    class PartnerPayoutIn(BaseModel):
        amount: str = ""

    class PartnerTokenIn(BaseModel):
        token: str

    @app.get("/api/partners/offer")
    def partners_offer(response: Response):
        import secrets

        from app.partner_auth import smtp_configured
        from app.partners import public_offer

        token = secrets.token_urlsafe(24)
        response.set_cookie(
            "yappo_form",
            token,
            httponly=False,
            secure=_cookie_secure(),
            samesite="lax",
            max_age=3600,
            path="/",
        )
        payload = public_offer()
        if app.state.partners_username:
            payload["partners_bot_username"] = app.state.partners_username
            payload["partners_menu_verified"] = app.state.partners_menu_verified
        payload["csrf"] = token
        payload["smtp"] = smtp_configured()
        return payload

    class PartnerLoginIn(BaseModel):
        login: str = Field(max_length=255)
        password: str = Field(max_length=128, repr=False)

    class PartnerCodeIn(BaseModel):
        code: str = Field("", max_length=32, repr=False)
        login: str = Field("", max_length=255)
        password: str = Field("", max_length=128, repr=False)

    @app.post("/api/partners/register")
    def partners_register(body: PartnerApplyIn, request: Request, response: Response, session: Session = Depends(get_session)):
        from app.models import Partner
        from app.partner_auth import open_session, register_partner
        from app.ratelimit import client_ip, limiter

        _check_form_csrf(request)
        if not limiter.allow(f"partner-reg:{client_ip(request)}", 8, 3600):
            raise HTTPException(status_code=429, detail="Слишком много регистраций. Попробуйте позже")
        try:
            result = register_partner(session, **body.model_dump())
            partner = session.get(Partner, result["partner_id"])
            raw, csrf = open_session(session, partner)
        except ServiceError as error:
            _raise(error)
        _set_partner_cookies(response, raw, csrf)
        result["csrf"] = csrf
        return result

    @app.post("/api/partners/login")
    def partners_login(body: PartnerLoginIn, request: Request, response: Response, session: Session = Depends(get_session)):
        from app.partner_auth import login_partner, open_session
        from app.ratelimit import client_ip, limiter

        _check_form_csrf(request)
        if not limiter.allow(f"partner-login:{client_ip(request)}", 10, 60):
            raise HTTPException(status_code=429, detail="Слишком много попыток входа. Подождите минуту")
        try:
            # Keep the account locked until the session is issued, so a
            # concurrent password reset revokes this session as well.
            partner = login_partner(session, body.login, body.password, commit=False)
            raw, csrf = open_session(session, partner)
        except ServiceError as error:
            _raise(error)
        _set_partner_cookies(response, raw, csrf)
        return {"ok": True, "csrf": csrf, "status": partner.status}

    @app.post("/api/partners/logout")
    def partners_logout(request: Request, response: Response, session: Session = Depends(get_session)):
        from app.partner_auth import drop_session, session_csrf

        raw = request.cookies.get("yappo_partner", "")
        if raw:
            csrf = request.cookies.get("yappo_partner_csrf", "")
            header = request.headers.get("x-csrf-token", "")
            expected = session_csrf(session, raw)
            if not csrf or not header or csrf != header or csrf != expected:
                raise HTTPException(status_code=403, detail="Сессия устарела. Обновите страницу")
        drop_session(session, raw)
        response.delete_cookie("yappo_partner", path="/")
        response.delete_cookie("yappo_partner_csrf", path="/")
        return {"ok": True}

    @app.post("/api/partners/verify-email")
    def partners_verify_email(body: PartnerCodeIn, partner=Depends(verification_partner), session: Session = Depends(get_session)):
        from app.partner_auth import confirm_email

        try:
            confirm_email(session, partner, body.code)
        except ServiceError as error:
            _raise(error)
        return {"ok": True}

    @app.post("/api/partners/resend")
    def partners_resend(partner=Depends(verification_partner), session: Session = Depends(get_session)):
        from app.partner_auth import resend_verification
        from app.ratelimit import limiter

        if not limiter.allow(f"partner-resend:{partner.id}", 5, 3600):
            raise HTTPException(429, "Слишком много запросов. Попробуйте позже")
        try:
            return {"ok": True, **resend_verification(session, partner)}
        except ServiceError as error:
            _raise(error)

    @app.post("/api/partners/password/forgot")
    def partners_forgot(body: PartnerCodeIn, request: Request, session: Session = Depends(get_session)):
        from app.partner_auth import request_password_reset
        from app.ratelimit import client_ip, limiter

        _check_form_csrf(request)
        if not limiter.allow(f"partner-reset:{client_ip(request)}", 5, 3600):
            raise HTTPException(status_code=429, detail="Слишком много запросов. Попробуйте позже")
        return request_password_reset(session, body.login)

    @app.post("/api/partners/password/reset")
    def partners_reset(body: PartnerCodeIn, request: Request, session: Session = Depends(get_session)):
        from app.partner_auth import reset_with_code
        from app.ratelimit import client_ip, limiter

        _check_form_csrf(request)
        if not limiter.allow(f"partner-reset-attempt:{client_ip(request)}", 10, 60):
            raise HTTPException(429, "Слишком много попыток. Попробуйте позже")
        try:
            reset_with_code(session, body.login, body.code, body.password)
        except ServiceError as error:
            _raise(error)
        return {"ok": True}

    @app.post("/api/partners/auth/telegram")
    def partners_telegram(body: TelegramAuthIn, request: Request, session: Session = Depends(get_session)):
        from app.ratelimit import client_ip, limiter

        if not limiter.allow(f"partner-mini:{client_ip(request)}", 30, 60):
            raise HTTPException(429, "Слишком много попыток. Попробуйте через минуту.")
        if not app.state.partners_username:
            raise HTTPException(503, "Бот партнёров пока недоступен. Попробуйте позже.")
        token = get_settings().partners_bot_token.strip()
        data = (verify_telegram_init_data(body.init_data, token, max_age=900)
                if len(body.init_data) <= 16384 else None)
        tg = data and data["user"]
        if not isinstance(tg, dict) or type(tg.get("id")) is not int or tg["id"] <= 0 or tg.get("is_bot"):
            raise HTTPException(401, "Откройте кабинет заново через кнопку в партнёрском боте.")
        try:
            user, _ = get_or_create_user(session, tg["id"], str(tg.get("username") or ""),
                                         str(tg.get("first_name") or ""))
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"token": sign_session(user.id, settings.app_secret + ":partner-portal", ttl_seconds=4 * 3600)}

    @app.post("/api/partners/auth/widget")
    async def partners_widget(request: Request, session: Session = Depends(get_session)):
        from app.partners import verify_login_widget

        payload = await request.json()
        if not isinstance(payload, dict) or not verify_login_widget(payload, settings.bot_token):
            raise HTTPException(status_code=401, detail="Не удалось проверить Telegram")
        try:
            user, _joined = get_or_create_user(
                session,
                int(payload["id"]),
                str(payload.get("username") or ""),
                str(payload.get("first_name") or ""),
                "",
            )
            session.commit()
        except ServiceError as error:
            _raise(error)
        return {"token": sign_session(user.id, settings.app_secret + ":partner-portal")}

    @app.post("/api/partners/auth/link")
    def partners_link_login(body: PartnerTokenIn, session: Session = Depends(get_session)):
        from app.partners import consume_login

        try:
            user = consume_login(session, body.token)
        except ServiceError as error:
            _raise(error)
        return {"token": sign_session(user.id, settings.app_secret + ":partner-portal")}

    @app.get("/api/partners/me")
    def partners_me(
        period: str = "half",
        user: User = Depends(portal_user),
        session: Session = Depends(get_session),
    ):
        from app.partners import dashboard, partner_view

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if period == "month":
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        elif now.day <= 15:
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            start = now.replace(day=16, hour=0, minute=0, second=0, microsecond=0)
        if period == "month" or now.day > 15:
            month = start.month + 1
            year = start.year + (1 if month == 13 else 0)
            month = 1 if month == 13 else month
            end = start.replace(year=year, month=month, day=1)
        else:
            end = start.replace(day=16)
        try:
            if period == "card":
                return partner_view(session, user)
            return dashboard(session, user, start, end)
        except ServiceError as error:
            if error.status == 403:
                return partner_view(session, user)
            _raise(error)

    @app.post("/api/partners/apply")
    def partners_apply(body: PartnerApplyIn, user: User = Depends(portal_user), session: Session = Depends(get_session)):
        from app.partners import apply_for_program, partner_view
        from app.ratelimit import limiter

        if not limiter.allow(f"partner-apply:{user.id}", 8, 3600):
            raise HTTPException(429, "Слишком много попыток. Попробуйте позже")
        delivery = {}
        try:
            apply_for_program(session, user, **body.model_dump(), delivery=delivery)
        except ServiceError as error:
            _raise(error)
        return {**partner_view(session, user), **delivery}

    @app.post("/api/partners/links")
    def partners_add_link(body: PartnerLinkIn, user: User = Depends(portal_user), session: Session = Depends(get_session)):
        from app.partners import add_link, partner_view

        try:
            add_link(session, user, body.title)
        except ServiceError as error:
            _raise(error)
        return partner_view(session, user)

    @app.post("/api/partners/requisites")
    def partners_requisites(body: PartnerPayIn, user: User = Depends(portal_user), session: Session = Depends(get_session)):
        from app.partners import partner_view, save_requisites

        try:
            save_requisites(session, user, body.method, body.requisites)
        except ServiceError as error:
            _raise(error)
        return partner_view(session, user)

    @app.get("/api/partners/payouts")
    def partners_payouts(user: User = Depends(portal_user), session: Session = Depends(get_session)):
        from app.partners import partner_view, payout_history

        return {"items": payout_history(session, user), "profile": partner_view(session, user)}

    @app.post("/api/partners/payouts")
    def partners_payout_request(body: PartnerPayoutIn, user: User = Depends(portal_user), session: Session = Depends(get_session)):
        from app.partners import partner_view, payout_history, request_payout

        try:
            request_payout(session, user, body.amount)
        except ServiceError as error:
            _raise(error)
        return {"items": payout_history(session, user), "profile": partner_view(session, user)}

    def owner_only(access: Access = Depends(staff_user)) -> Access:
        if not access.is_owner:
            raise HTTPException(403, "Только для владельца")
        return access

    @app.get("/api/admin/mail")
    def admin_mail(_owner: Access = Depends(owner_only)):
        from app.partner_mail import mail_status
        return {**mail_status(), "verification_enabled": get_settings().partner_require_verified_email}

    @app.post("/api/admin/mail/test")
    def admin_mail_test(owner: Access = Depends(owner_only), session: Session = Depends(get_session)):
        from app.models import AuditEntry
        from app.partner_mail import mail_status, send_test
        from app.ratelimit import limiter

        if not mail_status()["configured"]:
            raise HTTPException(503, "Добавьте настройки почты в секреты сервера.")
        if not limiter.allow(f"admin-mail:{owner.telegram_id}", 3, 600):
            raise HTTPException(429, "Лимит тестовых писем исчерпан. Повторите через 10 минут.")
        sent = send_test()
        session.add(AuditEntry(actor=owner.telegram_id, action="mail.test", target=owner.telegram_id,
                               detail="Провайдер принял письмо" if sent else "Ошибка отправки"))
        session.commit()
        if not sent:
            raise HTTPException(502, "Не удалось отправить письмо. Проверьте доступ отправителя.")
        return {"accepted": True}

    @app.get("/api/admin/audit")
    def audit_log(_owner: Access = Depends(owner_only), session: Session = Depends(get_session)):
        from app.models import AuditEntry
        rows = session.scalars(select(AuditEntry).order_by(AuditEntry.id.desc()).limit(100))
        return {"items": [{"id": row.id, "actor": row.actor, "target": row.target,
                           "action": row.action, "detail": row.detail, "at": row.created_at} for row in rows]}

    @app.get("/api/admin/partners")
    def admin_partners(_staff: Access = Depends(owner_only), session: Session = Depends(get_session)):
        from app.partners import admin_snapshot

        return admin_snapshot(session)

    @app.post("/api/admin/partners/{partner_id}/approve")
    def admin_partner_approve(partner_id: int, version: int = 0, _staff: Access = Depends(owner_only),
                             session: Session = Depends(get_session)):
        from app.partners import admin_snapshot, review_partner

        try:
            review_partner(session, partner_id, approve=True, actor=_staff.telegram_id, expected_version=version)
        except ServiceError as error:
            _raise(error)
        return admin_snapshot(session)

    @app.post("/api/admin/partners/{partner_id}/reject")
    def admin_partner_reject(partner_id: int, version: int = 0, _staff: Access = Depends(owner_only),
                             session: Session = Depends(get_session)):
        from app.partners import admin_snapshot, review_partner

        try:
            review_partner(session, partner_id, approve=False, actor=_staff.telegram_id, expected_version=version)
        except ServiceError as error:
            _raise(error)
        return admin_snapshot(session)

    def require_recent_owner(owner: Access, init_data: str) -> None:
        from app.ratelimit import limiter

        if not limiter.allow(f"payout-owner:{owner.telegram_id}", 12, 60):
            raise HTTPException(429, "Подождите минуту перед следующей операцией.")
        token = (get_settings().admin_bot_token or "").strip()
        signed = verify_telegram_init_data(init_data, token, max_age=600)
        sender = (signed or {}).get("user")
        if not isinstance(sender, dict) or sender.get("id") != owner.telegram_id:
            raise HTTPException(403, "Для этой операции заново откройте панель из админ-бота.")

    @app.post("/api/admin/partners/{partner_id}/resume-payouts")
    def admin_resume_payouts(partner_id: int, body: PayoutReviewIn, owner: Access = Depends(owner_only),
                             session: Session = Depends(get_session)):
        from app.partners import admin_snapshot, resume_payouts

        require_recent_owner(owner, body.init_data)
        try:
            resume_payouts(session, partner_id, actor=owner.telegram_id, review_id=body.review_id)
        except ServiceError as error:
            _raise(error)
        return admin_snapshot(session)

    @app.post("/api/admin/partner-payouts/{payout_id}/destination")
    def admin_payout_destination(payout_id: int, body: TelegramAuthIn, owner: Access = Depends(owner_only),
                                 session: Session = Depends(get_session)):
        from app.partners import payout_destination

        require_recent_owner(owner, body.init_data)
        try:
            recipient = payout_destination(session, payout_id, actor=owner.telegram_id)
        except ServiceError as error:
            _raise(error)
        return JSONResponse(recipient, headers={"Cache-Control": "private, no-store"})

    @app.post("/api/admin/partner-payouts/{payout_id}/{action}")
    def admin_payout_action(
        payout_id: int,
        action: str,
        _staff: Access = Depends(owner_only),
        session: Session = Depends(get_session),
    ):
        from app.partners import admin_snapshot, set_payout_status

        status = {"approve": "approved", "reject": "rejected", "paid": "paid"}.get(action)
        if status is None:
            raise HTTPException(status_code=404, detail="Нет такого действия")
        try:
            set_payout_status(session, payout_id, status, actor=_staff.telegram_id)
        except ServiceError as error:
            _raise(error)
        return admin_snapshot(session)

    class PromoCreateIn(BaseModel):
        code: str = ""

    class PromoActiveIn(BaseModel):
        active: bool = True

    class PromoRedeemIn(BaseModel):
        code: str = ""

    class PartnerNotifyIn(BaseModel):
        notify_sales: bool = True

    class AdminPromoIn(BaseModel):
        coins: int | None = None
        wardrobe_item_id: str | None = None
        wardrobe: list[str] | None = None
        secret_character_id: str | None = None
        mascot: str | None = None
        premium_days: int | None = None
        max_uses: int | None = None
        expires_at: str | None = None
        active: bool | None = None
        tier: str | None = None
        reward: dict | None = None

    class AdminTierIn(BaseModel):
        tier: str = ""
        audience_tier: str = ""

    @app.get("/api/partners/promo-codes")
    def partners_promo_list(partner=Depends(current_partner), session: Session = Depends(get_session)):
        from app.promo import list_partner_codes

        user = session.get(User, partner.user_id)
        try:
            return list_partner_codes(session, user)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/partners/promo-codes")
    def partners_promo_create(body: PromoCreateIn, partner=Depends(current_partner), session: Session = Depends(get_session)):
        from app.promo import create_partner_code, list_partner_codes

        user = session.get(User, partner.user_id)
        try:
            create_partner_code(session, user, body.code)
            return list_partner_codes(session, user)
        except ServiceError as error:
            _raise(error)

    @app.patch("/api/partners/promo-codes/{code_id}")
    def partners_promo_patch(
        code_id: int,
        body: PromoActiveIn,
        partner=Depends(current_partner),
        session: Session = Depends(get_session),
    ):
        from app.promo import list_partner_codes, set_partner_code_active

        user = session.get(User, partner.user_id)
        try:
            set_partner_code_active(session, user, code_id, body.active)
            return list_partner_codes(session, user)
        except ServiceError as error:
            _raise(error)

    @app.get("/api/partners/analytics")
    def partners_analytics(days: int = 30, partner=Depends(current_partner), session: Session = Depends(get_session)):
        from app.partners import analytics

        user = session.get(User, partner.user_id)
        try:
            return analytics(session, user, days)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/partners/notify-link")
    def partners_notify_link(partner=Depends(current_partner), session: Session = Depends(get_session)):
        from app.partners import issue_notify_link

        user = session.get(User, partner.user_id)
        try:
            return issue_notify_link(session, user, verified_username=app.state.partners_username or "")
        except ServiceError as error:
            _raise(error)

    @app.patch("/api/partners/notify")
    def partners_notify_toggle(body: PartnerNotifyIn, partner=Depends(current_partner), session: Session = Depends(get_session)):
        from app.partners import set_notify_sales

        user = session.get(User, partner.user_id)
        try:
            return set_notify_sales(session, user, body.notify_sales)
        except ServiceError as error:
            _raise(error)

    @app.post("/api/promo/redeem")
    def promo_redeem(body: PromoRedeemIn, request: Request, user: User = Depends(current_user), session: Session = Depends(get_session)):
        from app.promo import redeem_promo
        from app.ratelimit import limiter
        from app.services import serialize_user

        if not limiter.allow(f"promo:{user.id}", 5, 3600):
            raise HTTPException(status_code=429, detail="Слишком много попыток. Подождите час и попробуйте снова")
        try:
            result = redeem_promo(session, user, body.code)
        except ServiceError as error:
            _raise(error)
        result["user"] = serialize_user(session, user)
        return result

    @app.get("/api/admin/promo-codes")
    def admin_promo_codes(_staff: Access = Depends(owner_only), session: Session = Depends(get_session)):
        from app.promo import admin_list_codes

        return {"items": admin_list_codes(session)}

    @app.patch("/api/admin/promo-codes/{code_id}")
    def admin_promo_patch(
        code_id: int,
        body: AdminPromoIn,
        _staff: Access = Depends(owner_only),
        session: Session = Depends(get_session),
    ):
        from app.promo import admin_list_codes, admin_patch_code

        try:
            from app.models import AuditEntry
            session.add(AuditEntry(actor=_staff.telegram_id, action="promo.edit", target=code_id,
                                   detail=",".join(sorted(body.model_fields_set))[:96]))
            admin_patch_code(session, code_id, body.model_dump(exclude_unset=True))
        except ServiceError as error:
            _raise(error)
        return {"items": admin_list_codes(session)}

    @app.patch("/api/admin/partners/{partner_id}/tier")
    def admin_partner_tier(
        partner_id: int,
        body: AdminTierIn,
        _staff: Access = Depends(owner_only),
        session: Session = Depends(get_session),
    ):
        from app.partners import admin_snapshot
        from app.promo import admin_set_tier

        try:
            from app.models import AuditEntry
            session.add(AuditEntry(actor=_staff.telegram_id, action="partner.tier", target=partner_id,
                                   detail=(body.tier or body.audience_tier)[:96]))
            admin_set_tier(session, partner_id, body.tier or body.audience_tier)
        except ServiceError as error:
            _raise(error)
        return admin_snapshot(session)

    static_dir = settings.static_dir
    if static_dir and Path(static_dir).is_dir():
        root = Path(static_dir).resolve()

        asset_suffixes = {".riv", ".webp", ".png", ".jpg", ".jpeg", ".js", ".css", ".svg", ".map", ".json", ".woff", ".woff2"}

        @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
        def spa(full_path: str):
            # Disabled FastAPI documentation routes must not resolve to the Mini App.
            if full_path.split("/", 1)[0] in {"docs", "redoc", "openapi.json"}:
                raise HTTPException(status_code=404, detail="Not found")
            candidate = (root / full_path).resolve()
            if candidate.is_file() and (candidate == root or root in candidate.parents):
                cache = "no-cache"
                if candidate.parent == root / "assets":
                    cache = "public, max-age=31536000, immutable"
                elif candidate.suffix == ".webp":
                    cache = "public, max-age=3600"
                return FileResponse(candidate, headers={"Cache-Control": cache})
            if full_path.startswith("api/") or full_path.startswith("webhooks/") or full_path.startswith("admin-bot/"):
                raise HTTPException(status_code=404, detail="Not found")
            if Path(full_path).suffix.lower() in asset_suffixes:
                raise HTTPException(status_code=404, detail="Not found")
            index = root / "index.html"
            if index.is_file():
                return FileResponse(index, headers={"Cache-Control": "no-cache"})
            raise HTTPException(status_code=404, detail="Not found")

    return app


def configure_logging() -> None:
    """Uvicorn does not show INFO from app loggers unless they have their own handler."""
    log = logging.getLogger("yappo")
    log.setLevel(logging.INFO)
    if not any(getattr(handler, "_yappo", False) for handler in log.handlers):
        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        handler._yappo = True  # type: ignore[attr-defined]
        log.addHandler(handler)


configure_logging()
app = create_app()
