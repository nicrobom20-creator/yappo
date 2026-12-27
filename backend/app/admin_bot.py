"""Private admin bot. Strangers get one refusal and no data."""

import logging
import re

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from aiogram.dispatcher.middlewares.base import BaseMiddleware

from app import admin_views as views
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
    signup_counts,
    user_card,
)
from app import db as database
from app.clock import naive_utc
from app.config import get_settings
from app.services import ServiceError

logger = logging.getLogger("yappo.admin_bot")
router = Router()
REFUSAL = "Это служебный бот. Доступа нет."

_bot: Bot | None = None
_dp: Dispatcher | None = None

ADMIN_COMMANDS = [
    BotCommand(command="start", description="Что умеет бот"),
    BotCommand(command="users", description="Все регистрации"),
    BotCommand(command="today", description="Новые за сегодня"),
    BotCommand(command="applications", description="Заявки партнёров"),
    BotCommand(command="audit", description="Журнал операций"),
    BotCommand(command="stats", description="Сводка"),
    BotCommand(command="find", description="Найти пользователя"),
    BotCommand(command="premium", description="Выдать Premium"),
    BotCommand(command="subs", description="Подписки"),
    BotCommand(command="payments", description="Платежи"),
    BotCommand(command="admins", description="Кто имеет доступ"),
]


def panel_url() -> str:
    base = get_settings().webapp_url.strip().rstrip("/")
    if not base.startswith("https://"):
        return ""
    return f"{base}/admin"


def menu_button():
    from aiogram.types import MenuButtonWebApp

    url = panel_url()
    if not url:
        return None
    return MenuButtonWebApp(text="Панель", web_app=WebAppInfo(url=url))


def get_admin_bot() -> Bot:
    global _bot
    if _bot is None:
        token = get_settings().admin_bot_token
        if not token:
            raise RuntimeError("ADMIN_BOT_TOKEN не задан")
        _bot = Bot(token=token)
    return _bot


def get_admin_dispatcher() -> Dispatcher:
    global _dp
    if _dp is None:
        dispatcher = Dispatcher()
        dispatcher.include_router(router)
        _dp = dispatcher
    return _dp


class PrivateMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user is None or database.SessionLocal is None:
            return None
        # No directory, replies or administrative actions in groups or inline mode.
        message = event.message if isinstance(event, CallbackQuery) else event
        if isinstance(event, (Message, CallbackQuery)) and (
            not isinstance(message, Message) or message.chat.type != "private" or message.chat.id != user.id
        ):
            if isinstance(event, CallbackQuery):
                await event.answer("Открой личный чат с ботом")
            return None
        session = database.SessionLocal()
        try:
            access = resolve_admin(session, user.id)
            if access is None:
                answer = getattr(event, "answer", None)
                if answer is not None:
                    await answer(REFUSAL)
                return None
            data["access"] = access
            data["session"] = session
            return await handler(event, data)
        finally:
            session.close()


router.message.middleware(PrivateMiddleware())
router.callback_query.middleware(PrivateMiddleware())


def _help(access: Access) -> str:
    lines = ["<b>Yappo admin</b>   ·   " + ("Владелец" if access.is_owner else "Администратор"),
             "", "Пришли @ник, Telegram ID или код YP-, чтобы открыть карточку.",
             "/find — поиск по почте или ID"]
    if access.is_owner:
        lines.extend(["/users — все регистрации", "/today — новые сегодня",
                      "/applications — заявки партнёров", "/audit — журнал"])
    lines += ["", "/stats — сводка", "/subs — подписки", "/payments — заказы", "/admins — доступ"]
    if access.is_owner or access.can_invite:
        lines.append("/addadmin — добавить администратора")
    if access.is_owner:
        lines.extend(["", "/premium — выдать Premium", "/refund — вернуть Stars", "/invite — право приглашать",
                      "/deladmin — отозвать доступ", "/deleteuser — удалить аккаунт"])
    return "\n".join(lines)


async def _show(message: Message, view):
    text, markup = view
    await message.answer(text, reply_markup=markup, parse_mode="HTML", protect_content=True,
                         disable_web_page_preview=True)


def _start(session, access):
    s = signup_counts(session, naive_utc())
    text = [
        "<b>Yappo admin</b>   ·   " + ("Владелец" if access.is_owner else "Администратор"), "",
        f"Регистрации   <b>{s['users']}</b>     Сегодня   <b>+{s['new_today']}</b>",
        f"С @ником   <b>{s['with_username']}</b>     Premium   <b>{s['premium']}</b>", "",
        "Пришли @ник, Telegram ID или код YP-, чтобы открыть карточку.",
        "/help — список команд",
    ]
    if access.can_invite and not access.is_owner:
        text.append("/addadmin — добавить администратора")
    return "\n".join(text), views.home(access, panel_url())


@router.message(CommandStart())
async def cmd_start(message: Message, session, access: Access) -> None:
    await _show(message, _start(session, access))


@router.message(Command("help"))
async def cmd_help(message: Message, access: Access) -> None:
    await _show(message, (_help(access), views.home(access, panel_url())))


@router.message(Command("stats", "users", "today", "audit", "applications"))
async def cmd_overview(message: Message, command: CommandObject, session, access: Access) -> None:
    target = {"users": "list:all:0", "today": "list:today:0"}.get(command.command, command.command)
    try:
        await _show(message, views.screen(session, access, target))
    except ServiceError as error:
        await message.answer(str(error.detail))


@router.callback_query(F.data.startswith("ad:"))
async def admin_buttons(query: CallbackQuery, session, access: Access) -> None:
    action = (query.data or "")[3:]
    try:
        text, markup = (_start(session, access) if action == "home"
                        else views.screen(session, access, action))
    except ServiceError as error:
        await query.answer(str(error.detail)[:180], show_alert=True)
        return
    await query.answer()
    try:
        await query.message.edit_text(text, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


async def _lookup(message, query, session, access):
    if not query:
        await _show(message, views.screen(session, access, "find"))
        return
    found = search_users(session, query)
    if not found:
        await message.answer("Точного совпадения нет. Проверь ID или код YP-.")
    elif len(found) == 1:
        await _show(message, views.profile(session, access, found[0]))
    else:
        await message.answer("Несколько совпадений. Пришли код YP- нужного аккаунта.\n" +
                             "\n".join(f"№ {u.id} · {u.public_id or '—'}" for u in found),
                             protect_content=True)


@router.message(Command("find"))
async def cmd_find(message: Message, command: CommandObject, session, access: Access) -> None:
    await _lookup(message, (command.args or "").strip(), session, access)


@router.message(Command("premium"))
async def cmd_premium(message: Message, command: CommandObject, session, access: Access) -> None:
    if not access.is_owner:
        await message.answer("Только для владельца")
        return
    parts = (command.args or "").split()
    if len(parts) != 2 or not re.fullmatch(r"[0-9]{1,4}", parts[1]):
        await message.answer("Формат: /premium <id> <дни>")
        return
    found = search_users(session, parts[0])
    if len(found) != 1:
        await message.answer("Нужен один пользователь: id, почта или YP-номер.")
        return
    try:
        grant_premium(session, found[0], int(parts[1]), access)
        session.commit()
    except ServiceError as error:
        await message.answer(str(error.detail))
        return
    card = user_card(session, found[0], detailed=True)
    await _show(message, (views.profile_text(card), views.keyboard([views.back()])))


@router.message(Command("refund"))
async def cmd_refund(message: Message, command: CommandObject, session, access: Access) -> None:
    if not access.is_owner:
        await message.answer("Только для владельца")
        return
    charge = (command.args or "").strip()
    if not charge:
        await message.answer("Формат: /refund <telegram_payment_charge_id>")
        return
    from app.stars import refund_stars_charge

    try:
        result = await refund_stars_charge(session, charge)
    except ServiceError as error:
        await message.answer(str(error.detail))
        return
    if result == "ok":
        await message.answer("Stars возвращены, срок Premium пересчитан.")
    elif result == "duplicate":
        await message.answer("Этот платёж уже возвращён.")
    else:
        await message.answer("Не удалось закрыть платёж.")


@router.message(Command("subs"))
async def cmd_subs(message: Message, session) -> None:
    rows = list_subscriptions(session)
    if not rows:
        await message.answer("Подписок пока нет.")
        return
    lines = ["Подписки"]
    for row in rows[:25]:
        state = "активна" if row["premium"] else "истекла"
        who = views.clean(("@" + row["username"]) if row["username"] else row["public_id"] or row["name"])
        lines.append(f"{row['id']} · {who} · {state} · {views.date(row['premium_until'])} UTC")
    await message.answer("\n".join(lines), protect_content=True)


@router.message(Command("payments"))
async def cmd_payments(message: Message, session) -> None:
    rows = list_payments(session)
    if not rows:
        await message.answer("Платежей пока нет.")
        return
    lines = ["Платежи"]
    for row in rows[:25]:
        who = views.clean(("@" + row["username"]) if row["username"] else row["public_id"] or row["user_id"])
        unit = {"XTR": "Stars", "RUB": "₽"}.get(row["currency"], row["currency"])
        status = views.status_label(row["status"])
        plan = {"month": "месяц", "year": "год", "gift": "подарок"}.get(row["plan"], "заказ")
        test = " · тест" if row["test"] else ""
        lines.append(f"{row['amount']} {unit} · {plan} · {status} · {who}{test}")
    await message.answer("\n".join(lines), protect_content=True)


@router.message(Command("admins"))
async def cmd_admins(message: Message, session) -> None:
    rows = list_admins(session)
    if not rows:
        await message.answer("Список пуст. Задай OWNER_TELEGRAM_ID.")
        return
    lines = ["Доступ"]
    for row in rows:
        extra = ", может приглашать" if row["can_invite"] and row["role"] != "owner" else ""
        name = f" @{row['username']}" if row["username"] else ""
        lines.append(f"{row['role']} · {row['telegram_id']}{name}{extra}")
    await message.answer("\n".join(lines), protect_content=True)


@router.message(Command("addadmin"))
async def cmd_add(message: Message, command: CommandObject, access: Access, session) -> None:
    token = (command.args or "").strip().lstrip("@")
    if not re.fullmatch(r"[1-9][0-9]{0,15}", token):
        await message.answer("Формат: /addadmin <telegram id>")
        return
    try:
        add_admin(session, access, int(token))
        session.commit()
    except ServiceError as error:
        await message.answer(str(error.detail))
        return
    await message.answer(f"Администратор {token} добавлен.")


@router.message(Command("invite"))
async def cmd_invite(message: Message, command: CommandObject, access: Access, session) -> None:
    token = (command.args or "").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,15}", token):
        await message.answer("Формат: /invite <telegram id>")
        return
    try:
        row = set_can_invite(session, access, int(token), True)
        session.commit()
    except ServiceError as error:
        await message.answer(str(error.detail))
        return
    await message.answer(f"{row.telegram_id} теперь может приглашать.")


@router.message(Command("deladmin"))
async def cmd_deladmin(message: Message, command: CommandObject, access: Access, session) -> None:
    token = (command.args or "").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,15}", token):
        await message.answer("Формат: /deladmin <telegram id>")
        return
    try:
        remove_admin(session, access, int(token))
        session.commit()
    except ServiceError as error:
        await message.answer(str(error.detail))
        return
    await message.answer(f"Администратор {token} убран.")


@router.message(Command("deleteuser"))
async def cmd_delete(message: Message, command: CommandObject, access: Access, session) -> None:
    if not access.is_owner:
        await message.answer("Только для владельца")
        return
    parts = (command.args or "").split()
    if not parts or not re.fullmatch(r"[1-9][0-9]{0,9}", parts[0]) or int(parts[0]) > 2147483647:
        await message.answer("Формат: /deleteuser <внутренний ID>")
        return
    token = parts[0]
    from app.models import User
    user = session.get(User, int(token))
    if not user or not user.public_id:
        await message.answer("Аккаунт с кодом YP- не найден.")
        return
    if parts[1:] != [user.public_id]:
        await message.answer(f"Удаление необратимо. Сверь аккаунт {user.public_id}. Для подтверждения "
                             f"пришли /deleteuser {token} {user.public_id}", protect_content=True)
        return
    try:
        delete_user(session, access, int(token))
        session.commit()
    except ServiceError as error:
        await message.answer(str(error.detail))
        return
    await message.answer(f"Аккаунт {token} удалён.")


@router.callback_query()
async def partner_buttons(query: CallbackQuery, session, access: Access) -> None:
    if not access.is_owner or access.telegram_id != query.from_user.id:
        await query.answer("Только для владельца", show_alert=True)
        return
    from app.partners import review_partner, set_payout_status
    from app.services import ServiceError

    parts = (query.data or "").split(":")
    if not ((len(parts) in (3, 4) and parts[0] == "pa") or (len(parts) == 3 and parts[0] == "pp")):
        await query.answer()
        return
    kind, action, raw = parts[:3]
    try:
        version = int(parts[3]) if len(parts) == 4 else 0
        if not 0 <= version <= 2147483647:
            raise ValueError
        item_id = int(raw)
        if not 0 < item_id <= 2147483647:
            raise ValueError
    except ValueError:
        await query.answer("Не разобрал кнопку")
        return
    try:
        if kind == "pa" and action in {"ok", "no", "view"}:
            from app.models import Partner, User
            from app.partner_review import render_application
            if action == "view":
                partner = session.get(Partner, item_id)
                if not partner or (partner.application_number or 1) != (version or 1):
                    raise ServiceError(409, "Открой последнюю версию заявки")
                note = "Проверено"
            else:
                partner = review_partner(session, item_id, approve=action == "ok", actor=access.telegram_id,
                                         expected_version=version)
                note = "Заявку одобрили" if action == "ok" else "Заявку отклонили"
            await query.answer(note)
            if isinstance(query.message, Message):
                text, rows = render_application(partner, session.get(User, partner.user_id))
                rows.append([views.button("‹ Заявки партнёров", "applications")])
                try:
                    await query.message.edit_text(text, parse_mode="HTML", disable_web_page_preview=True,
                                                  reply_markup=views.keyboard(rows))
                except TelegramBadRequest as error:
                    if "message is not modified" not in error.message:
                        raise
            return
        elif kind == "pp" and action in {"ok", "back", "paid"}:
            from app.models import PartnerPayout

            if action == "ok":
                row = set_payout_status(session, item_id, "approved", actor=access.telegram_id)
            else:
                row = session.get(PartnerPayout, item_id)
                if row is None or row.status != "approved":
                    raise ServiceError(409, "Откройте актуальную заявку в панели")
            if action == "paid":
                note = "Отметка в журнале не переводит деньги. Подтвердите только совершённый перевод."
                buttons = [
                    [InlineKeyboardButton(text=f"Перевод {row.amount} ₽ выполнен", callback_data=f"pp:done:{item_id}")],
                    [InlineKeyboardButton(text="Назад", callback_data=f"pp:back:{item_id}")],
                ]
            else:
                note = "Реквизиты в панели → Партнёры. Перевод выполняется вручную."
                buttons = []
                if url := panel_url():
                    buttons.append([InlineKeyboardButton(text="Открыть панель", web_app=WebAppInfo(url=url))])
                buttons.append([InlineKeyboardButton(text="Отметить перевод", callback_data=f"pp:paid:{item_id}"),
                                InlineKeyboardButton(text="Отклонить", callback_data=f"pp:no:{item_id}")])
            await query.answer(note, show_alert=action == "paid")
            if isinstance(query.message, Message):
                try:
                    await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
                except TelegramBadRequest as error:
                    if "message is not modified" not in error.message:
                        raise
            return
        elif kind == "pp" and action == "no":
            set_payout_status(session, item_id, "rejected", actor=access.telegram_id)
            note = "Выплату отклонили"
        elif kind == "pp" and action == "done":
            set_payout_status(session, item_id, "paid", actor=access.telegram_id)
            note = "Отметили: выплачено"
        else:
            await query.answer()
            return
    except ServiceError as error:
        await query.answer(str(error.detail)[:180], show_alert=True)
        return
    await query.answer(note)
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)


@router.message()
async def fallback(message: Message, access: Access, session) -> None:
    raw = (message.text or "").strip()
    if re.fullmatch(r"@[A-Za-z0-9_]{1,64}|[0-9]{1,19}|[Yy][Pp]-[A-Za-z0-9]{1,13}", raw):
        await _lookup(message, raw, session, access)
    else:
        await cmd_help(message, access)
