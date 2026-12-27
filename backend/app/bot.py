"""Telegram bot: /start, admin stats, and mascot reminders."""

import asyncio
import logging
from datetime import datetime, timezone
from html import escape, unescape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)
from sqlalchemy.orm import Session

from app.config import get_settings
from app import db
from app.partner_rules import RULES_CALLBACK, SUPPORT_URL, rules_button, rules_click, rules_command
from app.reminders import StudyNote, is_reminder_due, local_today, study_note
from app.services import DEMO_ID_BASE, ServiceError, admin_stats, get_or_create_user, render_stats
from app.stars import apply_stars_success, create_stars_invoice, raw_update, stars_prices, validate_stars_pre_checkout

logger = logging.getLogger("yappo.bot")
router = Router()
_bot: Bot | None = None
_dp: Dispatcher | None = None


def get_bot() -> Bot:
    global _bot
    if _bot is None:
        _bot = Bot(token=get_settings().bot_token)
    return _bot


def get_dispatcher() -> Dispatcher:
    global _dp
    if _dp is None:
        dispatcher = Dispatcher()
        dispatcher.include_router(router)
        _dp = dispatcher
    return _dp


def menu_button(url: str):
    """Chat menu button. Only https can open a Mini App."""
    from aiogram.types import MenuButtonWebApp

    clean = (url or "").strip()
    if not clean.startswith("https://"):
        return None
    return MenuButtonWebApp(text="Yappo", web_app=WebAppInfo(url=clean))


PUBLIC_COMMANDS = [
    BotCommand(command="start", description="Открыть Yappo"),
    BotCommand(command="help", description="Помощь и команды"),
    BotCommand(command="how", description="Как всё устроено"),
    BotCommand(command="premium", description="Оплатить Premium"),
    BotCommand(command="pricing", description="Тарифы"),
    BotCommand(command="reminders", description="Напоминания"),
    BotCommand(command="subscription", description="Подписка"),
    BotCommand(command="privacy", description="Политика конфиденциальности"),
    BotCommand(command="terms", description="Пользовательское соглашение"),
    BotCommand(command="paysupport", description="Вопросы по оплате"),
    BotCommand(command="support", description="Поддержка"),
    BotCommand(command="partner", description="Партнёрская программа"),
    BotCommand(command="promo", description="Ввести промокод"),
]
BOT_DESCRIPTION = "Язык в Telegram. Сцены, испытания и разговор. Поддержка @vraelstudio"


def _public_base() -> str:
    settings = get_settings()
    return (settings.public_base_url or settings.webapp_url or "").strip().rstrip("/")


def _rollypay_premium_url() -> str:
    settings = get_settings()
    url = settings.webapp_url.strip().rstrip("/")
    if settings.rollypay_enabled and url.startswith("https://"):
        return f"{url}/premium"
    return ""


def _rollypay_terms() -> str:
    if not _rollypay_premium_url():
        return ""
    settings = get_settings()
    month = settings.premium_month_rub.removesuffix(".00")
    year = settings.premium_year_rub.removesuffix(".00")
    return (
        "СБП или карта через RollyPay\n"
        f"Месяц — {month} ₽, год — {year} ₽. Разовый платёж без автопродления.\n\n"
    )


def _payment_rows() -> list[list[InlineKeyboardButton]]:
    settings = get_settings()
    stars = stars_prices(settings)
    rows = []
    url = _rollypay_premium_url()
    if url:
        rows.append([InlineKeyboardButton(text="СБП или карта · RollyPay", web_app=WebAppInfo(url=url))])
    return rows + [
        [InlineKeyboardButton(text=f"Оплатить месяц · {stars['month']} Stars", callback_data="stars:month")],
        [InlineKeyboardButton(text=f"Оплатить год · {stars['year']} Stars", callback_data="stars:year")],
    ]


def partners_url(base: str | None = None) -> str:
    root = (base if base is not None else _public_base()).strip().rstrip("/")
    return f"{root}/partners" if root else "/partners"


def bot_description(base: str | None = None) -> str:
    """Learning pitch plus the partner line. Telegram allows 512 characters."""
    text = f"{BOT_DESCRIPTION}\nСтать партнёром и получать 50%: {partners_url(base)}"
    return text[:512]


def bot_short_description(base: str | None = None) -> str:
    """Short pitch with the partner URL when it still fits in 120 characters."""
    url = partners_url(base)
    for text in (
        f"Язык в Telegram. Партнёрам 50%: {url}",
        f"Партнёрам 50%: {url}",
        "Язык в Telegram. Партнёрам 50% с каждой оплаты.",
    ):
        if len(text) <= 120:
            return text
    return BOT_DESCRIPTION


HOW_CB = "learner:how"
HOW_IT_WORKS = (
    "Как всё устроено\n\n"
    "Выбери язык и цель от 5 до 45 минут в день. На карте открой первую сцену. "
    "Послушай собеседника и попробуй ответить. Микрофон можно пропустить.\n\n"
    "В «Практике дня» повторяй фразы, а в гардеробе выбирай вещи для спутника. "
    "Для списка команд отправь /help."
)


def _app_button(text: str, path: str = "") -> InlineKeyboardButton | None:
    base = get_settings().webapp_url.strip()
    url = base.rstrip("/") + path if path else base
    if base.startswith("https://"):
        # aiogram 3.17 passes newer Bot API button fields through unchanged.
        return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=url), style="primary")
    if base.startswith("http://"):
        return InlineKeyboardButton(text=text, url=url)
    return None


def open_keyboard(text: str = "Открыть Yappo", path: str = "") -> InlineKeyboardMarkup | None:
    button = _app_button(text, path)
    return InlineKeyboardMarkup(inline_keyboard=[[button]]) if button else None


def _link_keyboard(text: str, url: str) -> InlineKeyboardMarkup | None:
    if not url.startswith(("https://", "http://")):
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, url=url)]])


def premium_keyboard() -> InlineKeyboardMarkup | None:
    """Opens the Mini App on the Premium checkout."""
    url = get_settings().webapp_url.strip().rstrip("/")
    if url.startswith("https://"):
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Продлить Premium", web_app=WebAppInfo(url=f"{url}/premium")),
        ]])
    return open_keyboard()


def _real_chat(telegram_id: int | None) -> bool:
    from app.services import DEMO_ID_BASE

    value = int(telegram_id or 0)
    return 0 < value < DEMO_ID_BASE


async def notify_premium_activated(user) -> None:
    """Tell the buyer in Telegram. Guests and a missing bot token are skipped."""
    settings = get_settings()
    if not settings.bot_token or not _real_chat(user.telegram_id) or not user.premium_until:
        return
    text = f"Premium активирован до {user.premium_until.strftime('%d.%m.%Y')}"
    try:
        await get_bot().send_message(user.telegram_id, text)
    except TelegramForbiddenError:
        logger.info("premium notify blocked telegram_id=%s", user.telegram_id)
    except Exception:
        logger.exception("premium notify failed")


async def send_premium_reminder(user, text: str) -> str:
    """Send one renewal note. Returns sent, blocked, or error."""
    if not get_settings().bot_token or not _real_chat(user.telegram_id):
        return "skip"
    try:
        await get_bot().send_message(user.telegram_id, text, reply_markup=premium_keyboard())
    except TelegramForbiddenError:
        logger.info("premium reminder blocked telegram_id=%s", user.telegram_id)
        return "blocked"
    except Exception:
        logger.exception("premium reminder failed telegram_id=%s", user.telegram_id)
        return "error"
    return "sent"


def _session() -> Session:
    if db.SessionLocal is None:
        raise RuntimeError("database is not ready")
    return db.SessionLocal()


async def _learner_reply(message: Message, text: str, keyboard: InlineKeyboardMarkup | None,
                         *, html: bool = False) -> None:
    """Retry only an explicit Telegram rejection, never an ambiguous network timeout."""
    try:
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML" if html else None)
    except TelegramBadRequest:
        if keyboard is None and not html:
            raise
        logger.warning("learner message rejected, retrying without formatting or buttons")
        if html:
            for tag in ("<b>", "</b>", "<blockquote>", "</blockquote>"):
                text = text.replace(tag, "")
            text = unescape(text)
        await message.answer(text + "\n\nОткрыть Yappo можно через меню бота.", parse_mode=None)


def _start_note(user, session: Session | None = None) -> StudyNote:
    if user is not None and user.onboarded and user.language:
        from sqlalchemy import select

        from app.models import DailyPractice

        today = local_today(user.timezone, datetime.now(timezone.utc))
        if session is not None and session.scalar(select(DailyPractice.passed).filter_by(
            user_id=user.id, language=user.language, day=today,
        )):
            return StudyNote(
                "<b>Практика дня пройдена.</b>\nНа карте можно выбрать следующий урок или повторить знакомую сцену.",
                "Продолжить обучение", "",
            )
        return study_note(user, today, evening=False, review=False)
    return StudyNote(
        "<blockquote>For here or to go?</blockquote>\n"
        "В кафе так спрашивают «Здесь или с собой?»\n"
        "Если берёшь с собой, ответь <b>To go, please.</b>\n\n"
        "В Yappo можно тренироваться на шести языках голосом или текстом.",
        "Открыть Yappo", "",
    )


def _load_start_note(telegram_id: int, username: str, first_name: str) -> StudyNote:
    # The worker owns its session. A slow wake of Postgres must not freeze the bot.
    with _session() as session:
        user, _ = get_or_create_user(session, telegram_id, username, first_name)
        session.commit()
        return _start_note(user, session)


async def _welcome(message: Message, note: StudyNote, *, joined: bool = False) -> None:
    name = " ".join((message.from_user.first_name or "").split())[:64]
    greeting = f"Привет, {escape(name)}!" if name else "Привет!"
    text = f"<b>{greeting} Я Яппо.</b>\n\n{note.html}"
    if joined:
        text += "\n\nПриглашение принято. Бонусный опыт уже начислен."
    await _learner_reply(message, text, open_keyboard(note.button, note.path), html=True)


@router.message(CommandStart(ignore_case=True))
async def cmd_start(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return
    payload = (command.args or "").strip()
    if message.chat.type != "private":
        if payload.startswith(("pverify_", "preset_", "pn_")):
            return
        username = get_settings().bot_username.strip().lstrip("@") or "YappoLang_Bot"
        await _learner_reply(message, "Открой Yappo в личном чате с ботом.",
                             _link_keyboard("Перейти в Yappo", f"https://t.me/{username}"))
        return
    if payload == "partner":
        await cmd_partner(message, command)
        return
    if not payload:
        sender = message.from_user
        try:
            note = await asyncio.wait_for(asyncio.to_thread(
                _load_start_note, sender.id, sender.username or "", sender.first_name or "",
            ), timeout=1.2)
        except Exception as error:
            logger.warning("start profile unavailable (%s)", type(error).__name__)
            note = _start_note(None)
        await _welcome(message, note)
        return

    # Links with attribution, contact verification and checkout require a committed profile.
    session = _session()
    try:
        user, joined = get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username or "",
            message.from_user.first_name or "",
            command.args or "",
        )
        session.commit()
        if payload.startswith("pn_"):
            from app.partners import bind_notify_chat

            text = bind_notify_chat(session, payload[3:], message.chat.id)
            await message.answer(text)
            return
        if payload.startswith("pverify_") or payload.startswith("preset_"):
            from app.partner_auth import begin_bot_contact
            from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

            token = payload.split("_", 1)[1]
            purpose = "verify" if payload.startswith("pverify_") else "reset"
            found = begin_bot_contact(session, token, message.chat.id, purpose)
            if found is None:
                await message.answer("Ссылка для подтверждения номера уже не действует. Запросите новую в кабинете.")
                return
            keyboard = ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text="Отправить номер", request_contact=True)]],
                resize_keyboard=True,
                one_time_keyboard=True,
            )
            await message.answer("Нажмите кнопку и отправьте номер, который указали в кабинете.", reply_markup=keyboard)
            return
        if payload in {"paid", "fail"}:
            from app.services import sync_checkout

            result = await sync_checkout(session, user)
            keyboard = open_keyboard("Проверить оплату", "/premium")
            if payload == "fail":
                text = "Оплата не подтвердилась. Если деньги списались, выбери «Восстановить покупки» в приложении."
            elif result.get("state") == "paid" and result["user"]["premium"]:
                text = f"Premium активен до {result['user']['premium_until_label']}. Можно продолжить занятия."
                keyboard = open_keyboard("Продолжить обучение")
            elif result.get("state") == "waiting":
                text = "Платёж ещё в пути. Для проверки выбери «Восстановить покупки» в приложении."
            else:
                text = "Открой Yappo, чтобы проверить Premium."
            await _learner_reply(message, text, keyboard)
            return
        from app.analytics import CAMPAIGNS

        note = _start_note(None if payload in CAMPAIGNS else user, session)
        await _welcome(message, note, joined=joined)
    finally:
        session.close()


@router.message(F.contact, F.chat.type == "private")
async def partner_contact(message: Message) -> None:
    if message.contact is None or message.from_user is None:
        return
    if message.contact.user_id != message.from_user.id:
        await message.answer("Нужен именно ваш номер, с этого аккаунта.")
        return
    from app.partner_auth import confirm_contact

    session = _session()
    try:
        text = confirm_contact(session, message.chat.id, message.contact.phone_number or "", message.from_user.id)
    finally:
        session.close()
    if text:
        await message.answer(text)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Yappo учит язык маленькими шагами.\n"
        "/how — как всё устроено\n"
        "/start — открыть приложение\n"
        "/promo КОД — применить промокод\n"
        "/premium — способы оплаты Premium\n"
        "/pricing — тарифы\n"
        "/reminders on или off — напоминания\n"
        "/subscription — статус подписки\n"
        "/privacy — политика конфиденциальности\n"
        "/terms — пользовательское соглашение\n"
        "/paysupport — вопросы по оплате\n"
        "/partner — партнёрская программа и кабинет\n"
        "/support — поддержка @vraelstudio\n"
        "Напоминание придёт в выбранное время, если за день не было занятия.\n"
        "Ссылку для друга найдёшь в приложении, в разделе «Друзья».",
        reply_markup=open_keyboard(),
    )


@router.message(Command("how"))
async def cmd_how(message: Message) -> None:
    await _learner_reply(message, HOW_IT_WORKS, open_keyboard())


@router.callback_query(F.data == HOW_CB)
async def how_it_works_click(query: CallbackQuery) -> None:
    await query.answer()
    if query.message is not None:
        await cmd_how(query.message)


def pricing_text() -> str:
    settings = get_settings()
    stars = stars_prices(settings)
    base = _public_base()
    link = f"{base}/pricing" if base.startswith("http") else "/pricing"
    return (
        "Тарифы Yappo\n\n"
        f"Бесплатно — 0 ₽: {settings.free_lessons_per_day} урока в день, "
        f"{settings.free_chat_messages_per_day} сообщений AI-собеседнику в день, "
        "все 6 языков, карта и персонажи.\n\n"
        f"{_rollypay_terms()}Telegram Stars\n"
        f"Месяц — {stars['month']} Stars за {settings.premium_month_days} дней. "
        "Подписка, сама продлевается каждые 30 дней.\n"
        f"Год — {stars['year']} Stars за {settings.premium_year_days} дней. "
        "Разовый платёж, без автопродления.\n\n"
        f"Подробно: {link}\n"
        "Возврат и вопросы: /paysupport"
    )


def offer_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=_payment_rows())


@router.message(Command("pricing"))
@router.message(Command("premium"))
async def cmd_pricing(message: Message) -> None:
    await message.answer(pricing_text(), reply_markup=offer_keyboard())


@router.callback_query(F.data.in_({"stars:month", "stars:year"}))
async def stars_invoice_click(query: CallbackQuery) -> None:
    if query.from_user is None or query.data is None:
        await query.answer()
        return
    plan = query.data.split(":", 1)[1]
    session = _session()
    try:
        user, _ = get_or_create_user(
            session,
            query.from_user.id,
            query.from_user.username or "",
            query.from_user.first_name or "",
            "",
        )
        session.commit()
        try:
            link, _ = await create_stars_invoice(session, user, plan)
        except ServiceError as error:
            await query.answer(str(error.detail)[:180], show_alert=True)
            return
        await query.answer()
        if query.message is not None:
            await query.message.answer(f"Счёт Stars готов:\n{link}")
    finally:
        session.close()


@router.message(Command("privacy"))
async def cmd_privacy(message: Message) -> None:
    await message.answer(
        "Как Yappo хранит и использует данные.",
        reply_markup=_link_keyboard("Открыть политику", f"{_public_base()}/privacy"),
    )


def terms_text() -> str:
    settings = get_settings()
    stars = stars_prices(settings)
    return (
        "Пользовательское соглашение Yappo.\n\n"
        "Yappo Premium — цифровой доступ в приложении: уроки и собеседник без дневного лимита."
        f"\n\n{_rollypay_terms()}Telegram Stars\n"
        f"Месяц — {stars['month']} Stars за {settings.premium_month_days} дней. "
        "Это подписка Telegram Stars: она продлевается сама каждые 30 дней.\n"
        f"Год — {stars['year']} Stars за {settings.premium_year_days} дней, "
        "разовый платёж без автопродления.\n"
        "Возврат — через /paysupport. Доступ за этот платёж закрывается после возврата.\n"
        "Вопросы: @vraelstudio"
    )


@router.message(Command("terms"))
async def cmd_terms(message: Message) -> None:
    await message.answer(
        terms_text(), reply_markup=_link_keyboard("Открыть соглашение", f"{_public_base()}/terms"),
    )


PAYSUPPORT_TEXT = (
    "Оплата и возвраты.\n\n"
    "Если Stars списались, а Premium не открылся, напиши сюда: что покупал и когда. "
    "Мы сверим telegram_payment_charge_id и вернём Stars через Telegram, если платёж подтвердится.\n"
    "Карта и СБП — отдельный разовый счёт, его тоже можно разобрать здесь.\n"
    "Поддержка: @vraelstudio"
)


@router.message(Command("paysupport"))
async def cmd_paysupport(message: Message) -> None:
    await message.answer(PAYSUPPORT_TEXT, reply_markup=_link_keyboard("Написать в поддержку", SUPPORT_URL))


@router.message(Command("reminders"))
async def cmd_reminders(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return
    arg = (command.args or "").strip().lower()
    session = _session()
    try:
        user, _ = get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username or "",
            message.from_user.first_name or "",
            "",
        )
        if arg in {"off", "выкл", "0"}:
            user.reminders_on = False
            text = "Напоминания выключены. Вернуть: /reminders on"
        elif arg in {"on", "вкл", "1"}:
            user.reminders_on = True
            when = (user.reminder_time or "").strip() or "19:00"
            text = f"Напоминания включены. Яппо напишет в {when} по твоему времени."
        else:
            state = "включены" if user.reminders_on is not False else "выключены"
            text = f"Напоминания {state}. Команды: /reminders on и /reminders off"
        session.commit()
        await message.answer(text)
    finally:
        session.close()


@router.message(Command("subscription"))
async def cmd_subscription(message: Message) -> None:
    url = get_settings().webapp_url.strip().rstrip("/")
    text = (
        "Подписка Yappo.\n"
        "Статус и следующее списание — в приложении."
    )
    if url.startswith("https://"):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Открыть подписку", web_app=WebAppInfo(url=f"{url}/subscription")),
        ]])
    else:
        keyboard = open_keyboard()
    await message.answer(text, reply_markup=keyboard)


@router.message(Command("promo"), F.chat.type == "private")
async def cmd_promo(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return
    code = (command.args or "").strip()
    if not code:
        await message.answer(
            "Промокод партнёра вводят так: /promo CODE\n"
            "Например: /promo YAPPO-GO\n"
            "Код можно также ввести в приложении: Профиль или Гардероб → «Ввести промокод»."
        )
        return
    session = _session()
    try:
        user, _joined = get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username or "",
            message.from_user.first_name or "",
        )
        session.commit()
        from app.promo import redeem_promo

        try:
            result = redeem_promo(session, user, code)
        except ServiceError as error:
            await message.answer(str(error.detail))
            return
        lines = result.get("lines") or []
        extra = "\n".join(f"• {line}" for line in lines) if lines else "Награды уже были у вас."
        await message.answer(f"Промокод {result['code']} принят.\n{extra}")
    finally:
        session.close()


router.message.register(rules_command, Command("partner_rules"))
router.callback_query.register(rules_click, F.data == RULES_CALLBACK)


@router.message(Command("partner"))
async def cmd_partner(message: Message, command: CommandObject) -> None:
    if message.chat.type != "private" or message.from_user is None or message.chat.id != message.from_user.id:
        return
    from app.partners import cabinet_url, issue_login
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[rules_button()]])
    session = _session()
    try:
        user, _joined = get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username or "",
            message.from_user.first_name or "",
            "",
        )
        session.commit()
        from sqlalchemy import select

        from app.models import Partner

        partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
        if partner is None or partner.status in {"pending", "rejected"}:
            token = issue_login(session, user)
            intro = ("Заявка на проверке. Статус можно посмотреть в кабинете."
                     if partner and partner.status == "pending" else
                     "Для заявки откройте кабинет. Укажите канал, почту и придумайте пароль. "
                     "Не отправляйте пароль в чат.")
            await message.answer(
                intro + "\n\nСсылка для входа действует 20 минут. Не пересылайте её.\n" + cabinet_url(token),
                disable_web_page_preview=True, protect_content=True, reply_markup=keyboard,
            )
            return
        if partner.status != "active":
            await message.answer("Кабинет сейчас закрыт. Если это ошибка, напиши в @vraelstudio.",
                                 reply_markup=keyboard)
            return
        token = issue_login(session, user)
        await message.answer(
            "Кабинет партнёра. Ссылка одноразовая и живёт 20 минут.\n"
            f"{cabinet_url(token)}", disable_web_page_preview=True, protect_content=True, reply_markup=keyboard,
        )
    finally:
        session.close()


@router.message(Command("support"))
async def cmd_support(message: Message) -> None:
    await message.answer("Поддержка Yappo · @vraelstudio", reply_markup=_link_keyboard("Написать в поддержку", SUPPORT_URL))


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    settings = get_settings()
    if message.from_user is None or message.from_user.id != settings.admin_telegram_id or not settings.admin_telegram_id:
        await message.answer("Недостаточно прав.")
        return
    session = _session()
    try:
        await message.answer(render_stats(admin_stats(session)))
    finally:
        session.close()


async def dispatch_reminders(bot: Bot, session: Session, now=None) -> list[int]:
    """One study invitation at the learner's chosen time, including after a restart."""
    from datetime import timedelta

    from sqlalchemy import select, update

    from app.clock import naive_utc
    from app.engagement import in_rescue_window
    from app.models import Mistake, User

    eligible = (
        User.onboarded.is_(True), User.reminders_on.is_not(False),
        User.telegram_id > 0, User.telegram_id < DEMO_ID_BASE,
    )
    users = session.scalars(select(User).where(*eligible)).all()
    sent: list[int] = []
    for user in users:
        moment = now or datetime.now(timezone.utc)
        today = local_today(user.timezone, moment)
        # A previous release may have sent a separate evening or review note today.
        if any(day and day >= today for day in (user.last_reminder_date, user.streak_ping_date, user.mistake_ping)):
            continue
        if not is_reminder_due(
            reminder_time=(user.reminder_time or "").strip() or "19:00",
            timezone=user.timezone,
            last_study_date=user.last_study_date,
            last_reminder_date=user.last_reminder_date,
            now=moment,
        ):
            continue

        evening = in_rescue_window(user, moment)
        # Alternate flashcards with new material, even if a card stays unanswered.
        review = False
        if not evening and (not user.mistake_ping or today - user.mistake_ping >= timedelta(days=3)):
            review = session.scalar(select(Mistake.id).where(
                Mistake.user_id == user.id, Mistake.misses > 0,
                Mistake.due_at.is_(None) | (Mistake.due_at <= naive_utc(moment)),
            ).limit(1)) is not None
        note = study_note(user, today, evening=evening, review=review)
        keyboard = open_keyboard(note.button, note.path)
        if keyboard is None:
            continue

        # Reserve the local day before contacting Telegram. An overlapping worker
        # must not send a second notification or hold a DB lock during the request.
        values = {"last_reminder_date": today}
        if note.path == "/rescue":
            values["streak_ping_date"] = today
        elif note.path == "/mistakes":
            values["mistake_ping"] = today
        unchanged = (
            User.id == user.id, *eligible,
            User.telegram_id == user.telegram_id, User.timezone == user.timezone,
            User.reminder_time == user.reminder_time, User.language == user.language,
            User.last_study_date == user.last_study_date,
        )
        claimed = session.execute(update(User).where(
            *unchanged, User.last_reminder_date == user.last_reminder_date,
            User.mistake_ping == user.mistake_ping, User.streak_ping_date == user.streak_ping_date,
        ).values(**values).execution_options(synchronize_session="fetch"))
        session.commit()
        if claimed.rowcount != 1:
            continue

        async def send():
            await bot.send_message(user.telegram_id, note.html, parse_mode="HTML", reply_markup=keyboard)

        try:
            try:
                await send()
            except TelegramRetryAfter as error:
                await asyncio.sleep(float(error.retry_after) + 0.2)
                if local_today(user.timezone, now or datetime.now(timezone.utc)) != today:
                    continue
                still_due = session.scalar(select(User.id).where(*unchanged, User.last_reminder_date == today))
                session.commit()
                if still_due is None:
                    continue
                await send()
        except TelegramForbiddenError:
            logger.info("study reminder blocked")
            continue
        except Exception as error:
            # Delivery may already have succeeded on a timeout. Keep the day's
            # reservation instead of resending the same message on every poll.
            logger.warning("study reminder failed (%s)", type(error).__name__)
            continue
        sent.append(user.telegram_id)
        await asyncio.sleep(0.05)
    return sent


def _payment_extra(message: Message) -> dict:
    raw = ((raw_update().get("message") or {}).get("successful_payment")) or {}
    payment = message.successful_payment
    expiration = raw.get("subscription_expiration_date")
    if expiration is None:
        expiration = getattr(payment, "subscription_expiration_date", None)
    return {
        "is_recurring": bool(raw.get("is_recurring") or getattr(payment, "is_recurring", False)),
        "is_first_recurring": bool(raw.get("is_first_recurring") or getattr(payment, "is_first_recurring", False)),
        "expiration": int(expiration) if expiration else None,
    }


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    session = _session()
    try:
        ok, error = validate_stars_pre_checkout(
            session,
            telegram_id=query.from_user.id,
            currency=query.currency,
            total_amount=query.total_amount,
            payload=query.invoice_payload,
        )
        await query.answer(ok=ok, error_message=None if ok else error[:200])
    finally:
        session.close()


@router.message(F.successful_payment)
async def on_stars_paid(message: Message) -> None:
    """Premium is committed before this handler returns, ahead of the /api/me poll."""
    if message.from_user is None or message.successful_payment is None:
        return
    payment = message.successful_payment
    extra = _payment_extra(message)
    session = _session()
    try:
        status = apply_stars_success(
            session,
            telegram_id=message.from_user.id,
            charge_id=payment.telegram_payment_charge_id,
            payload=payment.invoice_payload,
            total_amount=payment.total_amount,
            currency=payment.currency,
            is_recurring=extra["is_recurring"],
            is_first_recurring=extra["is_first_recurring"],
            expiration=extra["expiration"],
        )
        if status == "ok":
            from app.models import User
            from sqlalchemy import select

            owner = session.scalar(select(User).where(User.telegram_id == message.from_user.id))
            if owner is not None:
                await notify_premium_activated(owner)
    finally:
        session.close()

FALLBACK_TEXT = (
    "Открой Yappo, чтобы начать урок или поговорить на свободную тему. "
    "Как всё устроено — /how. Все команды — /help."
)


@router.message(F.chat.type == "private", F.voice | F.audio)
async def on_voice_message(message: Message) -> None:
    await _learner_reply(
        message,
        "Я не прослушивал эту запись. Открой «Разговор» и нажми «Микрофон», чтобы сказать фразу.",
        open_keyboard("Открыть разговор", "/chat"),
    )


@router.message(F.text, F.chat.type == "private")
async def on_fallback_text(message: Message) -> None:
    await _learner_reply(message, FALLBACK_TEXT, open_keyboard())
