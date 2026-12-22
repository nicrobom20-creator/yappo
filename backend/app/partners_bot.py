"""Optional Telegram entry point for the existing partner portal."""
import asyncio
import logging

from aiogram import F, Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import BotCommand, Message
from fastapi import HTTPException, Request

from app.security import telegram_webhook_ok, telegram_webhook_token

PATH = "/webhooks/partners"
LEGACY_PATH = "/partners-bot/webhook"
logger = logging.getLogger("yappo.partners_bot")


def create_dispatcher() -> Dispatcher:
    from app.bot import cmd_partner

    dispatcher = Dispatcher()
    @dispatcher.message(Command("start", magic=F.args.startswith("pn_")))
    async def notifications(message: Message, command):
        if message.chat.type != "private":
            return
        from app.bot import _session
        from app.partners import bind_notify_chat
        with _session() as session:
            text = bind_notify_chat(session, command.args[3:], message.chat.id)
        await message.answer(text)

    dispatcher.message.register(cmd_partner, Command("start", "partner", "cabinet"))

    @dispatcher.message()
    async def help_message(message: Message):
        if message.chat.type == "private":
            await message.answer("Открыть кабинет или подать заявку — /partner. Поддержка — @vraelstudio.")

    return dispatcher


async def configure(app, settings):
    token = settings.partners_bot_token.strip()
    base = settings.public_base_url.strip().rstrip("/")
    secret = telegram_webhook_token(settings.app_secret, "partners")
    if not token or settings.app_secret == "change-me" or settings.bot_mode != "webhook" or not base.startswith("https://") or not secret:
        return
    if token.split(":")[0] in {v.strip().split(":")[0] for v in (settings.bot_token, settings.admin_bot_token)}:
        logger.error("partners bot needs its own Telegram identity")
        return
    try:
        bot = Bot(token=token)
        app.state.partners_bot = bot
        app.state.partners_dispatcher = create_dispatcher()
    except Exception as exc:
        logger.error("partners bot setup failed (%s)", type(exc).__name__)
        return
    url = base + PATH
    for wait in (0, 3, 10, 30):
        await asyncio.sleep(wait)
        try:
            current = await bot.get_webhook_info()
            if current.url == base + LEGACY_PATH:
                url = current.url
            if current.url and current.url != url:
                logger.warning("partners bot already has a different webhook, leaving it unchanged")
                return
            identity = await bot.get_me()
            await bot.set_webhook(url, secret_token=secret, allowed_updates=["message"], drop_pending_updates=False)
            if (await bot.get_webhook_info()).url == url:
                app.state.partners_username = identity.username
                logger.info("partners webhook verified")
                break
        except Exception as exc:
            logger.warning("partners webhook setup failed (%s)", type(exc).__name__)
    if getattr(app.state, "partners_username", None):
        try:
            await bot.set_my_commands([
                BotCommand(command="partner", description="Заявка и статус"),
                BotCommand(command="cabinet", description="Кабинет партнёра"),
            ])
        except Exception as exc:
            logger.warning("partners menu setup failed (%s)", type(exc).__name__)


async def receive(request: Request):
    from aiogram.types import Update
    from app.config import get_settings

    settings = get_settings()
    if not telegram_webhook_ok(request.headers.get("x-telegram-bot-api-secret-token"),
                               telegram_webhook_token(settings.app_secret, "partners")):
        raise HTTPException(403, "Invalid webhook")
    state = request.app.state
    if not settings.partners_bot_token or not getattr(state, "partners_username", None):
        raise HTTPException(503, "Бот партнёров пока недоступен")
    try:
        update = Update.model_validate(await request.json(), context={"bot": state.partners_bot})
    except ValueError:
        raise HTTPException(400, "Bad Telegram update") from None
    if update.message and update.message.chat.type == "private":
        await state.partners_dispatcher.feed_update(state.partners_bot, update)
    return {"ok": True}
