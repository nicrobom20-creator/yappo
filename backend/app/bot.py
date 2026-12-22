"""Telegram bot: /start, admin stats, and mascot reminders."""

import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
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
from app.reminders import is_reminder_due, local_today, parrot_daily_text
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


SUPPORT_URL = "https://t.me/vraelstudio"
PUBLIC_COMMANDS = [
    BotCommand(command="start", description="Открыть Yappo"),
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
    BotCommand(command="help", description="Как пользоваться"),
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


def start_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    url = get_settings().webapp_url.strip()
    if url.startswith("https://"):
        rows.append([InlineKeyboardButton(text="🦊 Открыть Yappo", web_app=WebAppInfo(url=url))])
    elif url.startswith("http://"):
        rows.append([InlineKeyboardButton(text="🦊 Открыть Yappo", url=url)])
    rows.append([InlineKeyboardButton(text="📖 Как всё устроено", callback_data=HOW_CB)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def info_keyboard() -> InlineKeyboardMarkup:
    base = _public_base()
    rows: list[list[InlineKeyboardButton]] = []
    url = get_settings().webapp_url.strip()
    if url.startswith("https://"):
        rows.append([InlineKeyboardButton(text="Открыть Yappo", web_app=WebAppInfo(url=url))])
    elif url.startswith("http://"):
        rows.append([InlineKeyboardButton(text="Открыть Yappo", url=url)])
    rows.extend(_payment_rows())
    if base.startswith("http"):
        rows.append([InlineKeyboardButton(text="Тарифы", url=f"{base}/pricing")])
        rows.append([InlineKeyboardButton(text="Политика конфиденциальности", url=f"{base}/privacy")])
        rows.append([InlineKeyboardButton(text="Пользовательское соглашение", url=f"{base}/terms")])
    rows.append([InlineKeyboardButton(text="Поддержка", url=SUPPORT_URL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def open_keyboard() -> InlineKeyboardMarkup | None:
    keyboard = info_keyboard()
    return keyboard if keyboard.inline_keyboard else None


def premium_keyboard() -> InlineKeyboardMarkup:
    """Opens the Mini App on the Premium checkout."""
    url = get_settings().webapp_url.strip().rstrip("/")
    if url.startswith("https://"):
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Продлить Premium", web_app=WebAppInfo(url=f"{url}/premium")),
        ]])
    return info_keyboard()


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


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject) -> None:
    if (command.args or "").strip() == "partner":
        await cmd_partner(message, command)
        return
    if message.from_user is None:
        return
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
        payload = (command.args or "").strip()
        if payload.startswith(("pverify_", "preset_", "pn_")) and message.chat.type != "private":
            return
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
        from app.analytics import CAMPAIGNS

        if payload in CAMPAIGNS:
            url = get_settings().webapp_url.strip()
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="Начать занятие", web_app=WebAppInfo(url=url))
            ]]) if url.startswith("https://") else open_keyboard()
            await message.answer(
                "☕ For here or to go?\n"
                "В кофейне так спрашивают, останешься ты или возьмёшь заказ с собой.\n\n"
                "С собой — To go, please.\nЗдесь — For here, please.\n\n"
                "В Yappo можно потренироваться в коротких разговорах. Начни с выбора языка.",
                reply_markup=keyboard,
            )
            return
        if payload in {"paid", "fail"}:
            from app.services import sync_checkout

            result = await sync_checkout(session, user)
            if payload == "fail":
                text = "Оплата не подтвердилась. Если деньги всё же списались, открой Yappo — мы проверим счёт."
            elif result.get("state") == "paid":
                session.refresh(user)
                until = user.premium_until.strftime("%d.%m.%Y") if user.premium_until else ""
                text = f"Premium активен до {until}. Кнопка ниже откроет приложение." if until else "Premium открыт."
            elif result.get("state") == "waiting":
                text = "Платёж ещё в пути. Открой Yappo — статус обновится сам."
            else:
                text = "Открой Yappo, чтобы проверить Premium."
            await message.answer(text, reply_markup=premium_keyboard())
            return
        name = user.first_name
        greeting = f"Привет, {name}!" if name else "Привет!"
        text = (
            f"{greeting} Я Yappo.\n\n"
            "Открой приложение, выбери язык и начни с короткого диалога. "
            "Для знакомства с возможностями нажми «Как всё устроено».\n\n"
            "Тарифы и способы оплаты — в /premium."
        )
        if joined:
            text += "\n\nПриглашение принято. Бонусный опыт уже начислен."
        await message.answer(text, reply_markup=start_keyboard())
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
        "/start — открыть приложение\n"
        "/promo КОД — применить промокод\n"
        "/premium — способы оплаты Premium\n"
        "/pricing — тарифы\n"
        "/reminders on или off — напоминания\n"
        "/subscription — статус подписки и отмена\n"
        "/privacy — политика конфиденциальности\n"
        "/terms — пользовательское соглашение\n"
        "/paysupport — вопросы по оплате\n"
        "/partner — партнёрская программа и кабинет\n"
        "/support — поддержка @vraelstudio\n"
        "Напоминание придёт в выбранное время, если за день не было занятия.\n"
        "Ссылку для друга найдёшь в приложении, в разделе «Друзья».",
        reply_markup=info_keyboard(),
    )


@router.callback_query(F.data == HOW_CB)
async def how_it_works_click(query: CallbackQuery) -> None:
    await query.answer()
    if query.message is not None:
        await query.message.answer(HOW_IT_WORKS, reply_markup=start_keyboard())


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
    await message.answer("Политика конфиденциальности.", reply_markup=info_keyboard())


def terms_text() -> str:
    settings = get_settings()
    stars = stars_prices(settings)
    return (
        "Пользовательское соглашение Yappo.\n\n"
        "Yappo Premium — цифровой доступ в приложении: уроки и собеседник без дневного лимита."
        f"\n\n{_rollypay_terms()}Telegram Stars\n"
        f"Месяц — {stars['month']} Stars за {settings.premium_month_days} дней. "
        "Это подписка Telegram Stars: она продлевается сама каждые 30 дней, "
        "пока ты не отменишь её в Telegram (Settings → My Stars / subscriptions). "
        "Оплаченный срок не сгорает в момент отмены.\n"
        f"Год — {stars['year']} Stars за {settings.premium_year_days} дней, "
        "разовый платёж без автопродления.\n"
        "Возврат — через /paysupport. Доступ за этот платёж закрывается после возврата.\n"
        "Вопросы: @vraelstudio"
    )


@router.message(Command("terms"))
async def cmd_terms(message: Message) -> None:
    await message.answer(terms_text(), reply_markup=info_keyboard())


PAYSUPPORT_TEXT = (
    "Оплата и возвраты.\n\n"
    "Если Stars списались, а Premium не открылся, напиши сюда: что покупал и когда. "
    "Мы сверим telegram_payment_charge_id и вернём Stars через Telegram, если платёж подтвердится.\n"
    "Подписку на месяц можно остановить в Telegram: Настройки → Stars → подписки. "
    "До конца оплаченных 30 дней доступ остаётся.\n"
    "Карта и СБП — отдельный разовый счёт, его тоже можно разобрать здесь.\n"
    "Поддержка: @vraelstudio"
)


@router.message(Command("paysupport"))
async def cmd_paysupport(message: Message) -> None:
    await message.answer(PAYSUPPORT_TEXT, reply_markup=info_keyboard())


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
        "Статус, следующее списание и отмена — в приложении. "
        "После отмены доступ остаётся до конца оплаченного срока, новые списания не идут."
    )
    if url.startswith("https://"):
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Открыть подписку", web_app=WebAppInfo(url=f"{url}/subscription")),
        ]])
    else:
        keyboard = info_keyboard()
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


@router.message(Command("partner"))
async def cmd_partner(message: Message, command: CommandObject) -> None:
    if message.chat.type != "private" or message.from_user is None or message.chat.id != message.from_user.id:
        return
    from app.partners import apply_for_program, cabinet_url, issue_login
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
        channel = (command.args or "").strip() if command.command == "partner" else ""
        if command.command in {"start", "cabinet"} and (partner is None or partner.status in {"pending", "rejected"}):
            token = issue_login(session, user)
            await message.answer(
                "Партнёрская программа Yappo. Заявка и её статус доступны в кабинете. "
                "Ссылка для входа действует 20 минут. Не пересылай её.\n" + cabinet_url(token),
                disable_web_page_preview=True,
            )
            return
        if partner is None or partner.status == "rejected":
            if len(channel) < 2:
                await message.answer(
                    "Партнёрская программа Yappo: 50% чистой выручки с покупок по твоей ссылке.\n"
                    "Чтобы оставить заявку, напиши название канала:\n"
                    "/partner English Daily"
                )
                return
            try:
                apply_for_program(session, user, channel)
            except ServiceError as error:
                await message.answer(str(error.detail))
                return
            await message.answer(
                "Заявку получили. Проверить статус — /partner."
            )
            return
        if partner.status == "pending":
            await message.answer("Заявка ещё на проверке. Проверить статус — /partner.")
            return
        if partner.status != "active":
            await message.answer("Кабинет сейчас закрыт. Если это ошибка, напиши в @vraelstudio.")
            return
        token = issue_login(session, user)
        await message.answer(
            "Кабинет партнёра. Ссылка одноразовая и живёт 20 минут.\n"
            f"{cabinet_url(token)}", disable_web_page_preview=True
        )
    finally:
        session.close()


@router.message(Command("support"))
async def cmd_support(message: Message) -> None:
    await message.answer("Поддержка: @vraelstudio", reply_markup=info_keyboard())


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
    """One parrot note per user per local day.

    Runs on the process loop, including the first tick after a Render wake, so a
    missed 19:00 still goes out later the same day. Empty study time means 19:00.
    """
    from datetime import datetime, timezone

    from sqlalchemy import select

    from app.models import User

    moment = now or datetime.now(timezone.utc)
    users = session.scalars(select(User).where(User.onboarded.is_(True))).all()
    sent: list[int] = []
    for user in users:
        if not user.telegram_id or user.telegram_id <= 0 or user.telegram_id >= DEMO_ID_BASE:
            continue
        if user.reminders_on is False:
            continue
        when = (user.reminder_time or "").strip() or "19:00"
        if not is_reminder_due(
            reminder_time=when,
            timezone=user.timezone or "Europe/Moscow",
            last_study_date=user.last_study_date,
            last_reminder_date=user.last_reminder_date,
            now=moment,
        ):
            continue
        today = local_today(user.timezone or "Europe/Moscow", moment)
        text = parrot_daily_text(user.streak or 0, today)
        try:
            await bot.send_message(user.telegram_id, text, reply_markup=open_keyboard())
        except TelegramRetryAfter as error:
            await asyncio.sleep(float(getattr(error, "retry_after", 1)) + 0.2)
            try:
                await bot.send_message(user.telegram_id, text, reply_markup=open_keyboard())
            except Exception:
                logger.exception("reminder retry failed for %s", user.id)
                continue
        except TelegramForbiddenError:
            logger.info("reminder blocked telegram_id=%s", user.telegram_id)
            user.last_reminder_date = today
            continue
        except Exception:
            logger.exception("reminder failed for %s", user.id)
            continue
        user.last_reminder_date = today
        sent.append(user.telegram_id)
        await asyncio.sleep(0.05)
    session.commit()
    return sent


async def dispatch_care(bot: Bot, session: Session, now=None) -> list[int]:
    """Streak rescue and the daily «Повторим 5 слов?» note. /reminders off skips both."""
    from datetime import datetime, timezone

    from sqlalchemy import func, select

    from app.engagement import in_rescue_window
    from app.models import Mistake, User
    from app.reminders import streak_ping_text

    moment = now or datetime.now(timezone.utc)
    users = session.scalars(select(User).where(User.onboarded.is_(True))).all()
    sent: list[int] = []
    for user in users:
        if not user.telegram_id or user.telegram_id <= 0 or user.telegram_id >= DEMO_ID_BASE:
            continue
        if user.reminders_on is False:
            continue
        today = local_today(user.timezone or "Europe/Moscow", moment)
        if in_rescue_window(user, moment) and user.streak_ping_date != today:
            text = streak_ping_text(int(user.streak or 0))
            if await _send_care(bot, user, text):
                user.streak_ping_date = today
                sent.append(int(user.telegram_id))
        local = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
        try:
            from zoneinfo import ZoneInfo

            hour = local.astimezone(ZoneInfo(user.timezone or "Europe/Moscow")).hour
        except Exception:
            hour = 0
        if hour >= 18 and user.mistake_ping != today:
            count = session.scalar(
                select(func.count()).select_from(Mistake).where(Mistake.user_id == user.id, Mistake.misses > 0)
            ) or 0
            if int(count) > 0 and await _send_care(bot, user, "Повторим 5 слов? Яппо отложил то, что сегодня не село."):
                user.mistake_ping = today
                sent.append(int(user.telegram_id))
    session.commit()
    return sent


async def _send_care(bot: Bot, user, text: str) -> bool:
    try:
        await bot.send_message(user.telegram_id, text, reply_markup=open_keyboard())
    except TelegramRetryAfter as error:
        await asyncio.sleep(float(getattr(error, "retry_after", 1)) + 0.2)
        try:
            await bot.send_message(user.telegram_id, text, reply_markup=open_keyboard())
        except Exception:
            logger.exception("care retry failed for %s", user.id)
            return False
    except TelegramForbiddenError:
        return False
    except Exception:
        logger.exception("care failed for %s", user.id)
        return False
    await asyncio.sleep(0.05)
    return True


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
    "Нажми «Открыть Yappo», чтобы продолжить урок или поговорить со спутником. "
    "Список команд доступен в /help."
)


@router.message(F.text, F.chat.type == "private")
async def on_fallback_text(message: Message) -> None:
    await message.answer(FALLBACK_TEXT, reply_markup=start_keyboard())
