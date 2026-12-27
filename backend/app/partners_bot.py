"""Optional Telegram entry point for the existing partner portal."""
import asyncio
import logging

from aiogram import F, Bot, Dispatcher
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, Message, WebAppInfo,
)
from fastapi import HTTPException, Request

from app.partner_rules import RULES_CALLBACK, rules_button, rules_click, rules_command
from app.security import telegram_webhook_ok, telegram_webhook_token

PATH = "/webhooks/partners"
LEGACY_PATH = "/partners-bot/webhook"
logger = logging.getLogger("yappo.partners_bot")


def create_dispatcher(base: str | None = None) -> Dispatcher:
    from app.bot import cmd_partner, partners_url

    dispatcher = Dispatcher()
    site = partners_url(base)
    dispatcher.message.register(rules_command, Command("rules", "partner_rules"))
    dispatcher.callback_query.register(rules_click, F.data == RULES_CALLBACK)

    def buttons(cabinet_first=False):
        rows = [
            [InlineKeyboardButton(text="Открыть сайт", web_app=WebAppInfo(url=site))],
            [InlineKeyboardButton(text="Личный кабинет", web_app=WebAppInfo(url=site + "/telegram"))],
        ]
        if cabinet_first:
            rows.reverse()
        rows.append([rules_button()])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @dispatcher.message(Command("start", magic=F.args.startswith("pn_")))
    async def notifications(message: Message, command):
        if message.chat.type != "private":
            return
        from app.bot import _session
        from app.partners import bind_notify_chat
        with _session() as session:
            text = bind_notify_chat(session, command.args[3:], message.chat.id)
        await message.answer(text)

    @dispatcher.message(Command("start", "partner", "cabinet", "link"))
    async def open_portal(message: Message, command: CommandObject):
        if message.chat.type != "private" or not message.from_user or message.chat.id != message.from_user.id:
            return
        if command.command == "link" or not site.startswith("https://"):
            return await cmd_partner(message, CommandObject(command="cabinet"))
        await message.answer(
            "Партнёрская программа Yappo\n\n"
            "На сайте можно изучить условия и рассчитать доход. В кабинете — подать заявку, "
            "создать ссылку и проверить начисления. Почту и пароль вводите только в форме кабинета.\n\n"
            "Если кнопки не открываются, отправьте /link для входа в браузере.",
            reply_markup=buttons(command.command == "cabinet" or command.args == "partner" or bool(command.command == "partner" and command.args)),
        )

    @dispatcher.message()
    async def help_message(message: Message):
        if message.chat.type == "private":
            await message.answer("Сайт и кабинет партнёра — /start. Правила начислений — /rules. Поддержка — @vraelstudio.",
                                 reply_markup=buttons() if site.startswith("https://") else None)

    return dispatcher


async def configure(app, settings):
    from app.bot import partners_url

    app.state.partners_menu_verified = False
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
        app.state.partners_dispatcher = create_dispatcher(base)
    except Exception as exc:
        logger.error("partners bot setup failed (%s)", type(exc).__name__)
        return
    url = base + PATH
    required = app.state.partners_dispatcher.resolve_used_update_types()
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
            await bot.set_webhook(url, secret_token=secret, allowed_updates=required, drop_pending_updates=False)
            info = await bot.get_webhook_info()
            subscriptions = getattr(info, "allowed_updates", None)
            if info.url == url and (not subscriptions or set(required) <= set(subscriptions)):
                app.state.partners_username = identity.username
                logger.info("partners webhook verified")
                break
        except Exception as exc:
            logger.warning("partners webhook setup failed (%s)", type(exc).__name__)
    if getattr(app.state, "partners_username", None):
        menu = MenuButtonWebApp(text="Сайт", web_app=WebAppInfo(url=partners_url(base)))
        for wait in (0, 3, 10, 30):
            await asyncio.sleep(wait)
            try:
                await bot.set_chat_menu_button(menu_button=menu)
                current_menu = await bot.get_chat_menu_button()
                if (isinstance(current_menu, MenuButtonWebApp) and current_menu.text == menu.text
                        and current_menu.web_app.url == menu.web_app.url):
                    app.state.partners_menu_verified = True
                    break
                logger.warning("partners menu does not match the portal")
            except Exception as exc:
                logger.warning("partners menu setup failed (%s)", type(exc).__name__)
        try:
            await bot.set_my_commands([
                BotCommand(command="start", description="Открыть партнёрский сайт"),
                BotCommand(command="cabinet", description="Кабинет партнёра"),
                BotCommand(command="partner", description="Заявка и статус"),
                BotCommand(command="rules", description="Правила начислений и выплат"),
                BotCommand(command="link", description="Одноразовая ссылка для браузера"),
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
    message = update.message or (update.callback_query and update.callback_query.message)
    if isinstance(message, Message) and message.chat.type == "private":
        await state.partners_dispatcher.feed_update(state.partners_bot, update)
    return {"ok": True}
