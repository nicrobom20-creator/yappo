"""Private Telegram screens. Callback payloads contain only fixed verbs and record IDs."""
from html import escape
import re

from aiogram.types import CopyTextButton, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from sqlalchemy import select

from app.admin_directory import DirectoryIn, SEGMENTS, directory
from app.admin_service import Access, require_owner, stats, user_card
from app.content import LANGUAGES
from app.models import AuditEntry, Partner, User
from app.services import ServiceError, is_real_telegram


def button(label, data):
    return InlineKeyboardButton(text=label, callback_data="ad:" + data)


def keyboard(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


def home(access: Access, url: str):
    rows = []
    if url:
        rows.append([InlineKeyboardButton(text="Открыть панель", web_app=WebAppInfo(url=url))])
    if access.is_owner:
        rows.append([button("Все регистрации", "list:all:0"), button("Сегодня", "list:today:0")])
    rows.append([button("Сводка", "stats"), button("Найти человека", "find")])
    if access.is_owner:
        rows.append([button("Без уроков", "list:newbie:0"), button("Premium", "list:premium:0")])
        rows.append([button("Заявки партнёров", "applications"), button("Журнал", "audit")])
    return keyboard(rows)


def back():
    return [button("‹ Меню", "home")]


def clean(value, size=64):
    # Telegram HTML formatting and single-line button labels must survive arbitrary profile names.
    return " ".join(re.sub(r"[\u202a-\u202e\u2066-\u2069]", "", str(value)).split())[:size]


def date(value):
    return value[:16].replace("T", " ") if value else "—"


def status_label(value):
    return {"paid": "оплачен", "refunded": "возврат", "failed": "ошибка", "pending": "ожидание",
            "expired": "истёк", "cancelled": "отменён"}.get(value, value)


def handle(row):
    if row["username"]:
        return "@" + clean(row["username"], 40)
    return "Без @ника" if row["telegram_id"] else "По почте" if row["account"] == "email" else "Гость"


def report(session, access):
    s = stats(session)
    first = s["first_lesson_percent"]
    text = [
        "<b>Yappo · Сводка</b>", date(s["as_of"]) + " UTC", "",
        f"<b>{s['users']} регистраций</b> · сегодня +{s['new_today']} · за 7 дней +{s['new_7d']}",
        f"Telegram · {s['telegram']}   С @ником · {s['with_username']}",
        f"Заполнили профиль · {s['onboarded']}",
        f"Прошли урок · {s['first_lesson_users']}" + (f" ({first}%)" if first is not None else ""),
        f"Завершено уроков · {s['completed_lessons']}", "",
        "<b>Учились за 1 / 7 / 30 дней</b>",
        f"{s['dau']} / {s['wau']} / {s['mau']}", "",
        f"<b>Premium</b> · {s['premium']} активных",
        f"Получено · {s['revenue_rub']:,.2f} ₽ и {s['stars_received']} Stars",
    ]
    if s["invalid_payments"]:
        text.append(f"Требуют сверки · {s['invalid_payments']}")
    rows = [[button("Регистрации", "list:all:0"), button("Активны", "list:active:0")]] if access.is_owner else []
    return "\n".join(text), keyboard(rows + [back()])


def registrations(session, access, key, cursor):
    data = directory(session, access, DirectoryIn(segment=key, before=max(cursor, 0), after=max(-cursor, 0)), limit=6)
    lines = [f"<b>Люди · {SEGMENTS[key]}</b>  {data['total']}", "Дата регистрации по UTC"]
    rows = []
    for item in data["users"]:
        title = handle(item)
        name = clean(item["name"], 26) or "Без имени"
        lines.extend(("", f"<b>{escape(title)}</b> · {escape(name)}" + (" · Premium" if item["premium"] else ""),
                      f"<code>{escape(item['public_id']) or item['id']}</code>   {date(item['created_at'])}"))
        rows.append([button(f"{title} · {name}"[:58], f"user:{item['id']}:{key}:{cursor}")])
    if not data["users"]:
        lines += ["", "По этому фильтру пока никого нет."]
    page = []
    if data["after"]:
        page.append(button("‹ Новее", f"list:{key}:-{data['after']}"))
    if data["before"]:
        page.append(button("Раньше ›", f"list:{key}:{data['before']}"))
    if page:
        rows.append(page)
    rows += [[button("Фильтры", "filters"), button("‹ Меню", "home")]]
    return "\n".join(lines), keyboard(rows)


def profile_text(card):
    lang = LANGUAGES.get(card["language"], {}).get("name", "Не выбран")
    name = escape(clean(card["name"], 96)) or "Без имени"
    lines = [
        f"<b>{name}</b> · {escape(handle(card))}",
        f"№ {card['id']} · <code>{escape(card['public_id'] or '—')}</code>",
        f"Telegram ID · <code>{card['telegram_id'] or '—'}</code>",
        f"Почта · {escape(clean(card['email'], 255)) or '—'}",
        f"Регистрация · {date(card['created_at'])} UTC",
        f"Последнее занятие · {date(card['last_study_at'])} UTC",
        "", f"<b>{lang}</b> · уровень в игре {card['level']}",
        f"{card['xp']} XP · серия {card['streak']} дн.",
    ]
    if "lessons_completed" in card:
        lines += [
            f"Уроки · {card['lessons_completed']}   Ошибки · {card['lesson_mistakes']}",
            f"Словарь · {card['words']}   Достижения · {card['achievements']}",
            f"Монеты · {card['coins']}   Цель · {card['daily_goal']} мин",
            f"Чат · {card['chats']}   Реплики в звонках · {card['call_turns']}",
            "Источник · " + escape(card["source_label"]),
            "", f"<b>Покупки · {card['paid_count']}</b>",
            f"{card['paid_rub']} ₽ · {card['paid_stars']} Stars",
        ]
    lines.append("Premium · " + (f"до {date(card['premium_until'])} UTC" if card["premium"] else "неактивен"))
    if card["payments"]:
        last = card["payments"][0]
        unit = {"XTR": "Stars", "RUB": "₽"}.get(last["currency"], last["currency"])
        status = status_label(last["status"])
        lines.append(f"Последний заказ · {escape(last['amount'])} {escape(unit)} · {escape(status)}"
                     + (" · тест" if last["test"] else ""))
    return "\n".join(lines)


def profile(session, access, user, origin=None):
    if not user or (origin and not is_real_telegram(user) and not user.email):
        raise ServiceError(404, "Аккаунт не найден")
    card = user_card(session, user, detailed=access.is_owner)
    rows = []
    if access.is_owner:
        copies = [InlineKeyboardButton(text="Копировать " + label, copy_text=CopyTextButton(text=str(value)))
                  for label, value in (("@ник", ("@" + card["username"]) if card["username"] else None),
                                       ("ID", card["telegram_id"]), ("код", card["public_id"])) if value]
        if copies:
            rows.append(copies[:2])
    if origin:
        rows.append([button("‹ К списку", origin)])
    rows.append(back())
    return profile_text(card), keyboard(rows)


def journal(session, access):
    require_owner(access)
    lines = ["<b>Журнал · 10 последних операций</b>"]
    for row in session.scalars(select(AuditEntry).order_by(AuditEntry.id.desc()).limit(10)):
        lines.extend(["", f"{date(row.created_at.isoformat())} UTC · {row.actor or 'Система'}",
                      f"{escape(row.action)} · № {row.target}"])
    if len(lines) == 1:
        lines.append("Пока нет записей.")
    return "\n".join(lines), keyboard([back()])


def applications(session, before):
    """The owner can still review pending applications when a notification was missed."""
    query = select(Partner.id, Partner.channel, Partner.audience, Partner.application_number).where(
        Partner.status == "pending")
    if before:
        query = query.where(Partner.id < before)
    items = session.execute(query.order_by(Partner.id.desc()).limit(7)).all()
    text = ["<b>Партнёры · на проверке</b>"]
    rows = []
    for row in items[:6]:
        number = row.application_number or 0
        title = clean(row.channel, 42) or "Без названия"
        audience = f"{row.audience:,}".replace(",", " ") if row.audience else "нет данных"
        text.extend(["", f"№{row.id} · <b>{escape(title)}</b>" + (" · повторная" if number > 1 else ""),
                     "Аудитория · " + audience])
        rows.append([InlineKeyboardButton(text=f"№{row.id} · {title}", callback_data=f"pa:view:{row.id}:{number}")])
    if not items:
        text.append("Больше заявок нет." if before else "Открытых заявок нет.")
    if len(items) > 6:
        rows.append([button("Ещё заявки ›", f"applications:{items[5].id}")])
    rows.append([button("К началу" if before else "Обновить", "applications"), button("‹ Меню", "home")])
    return "\n".join(text), keyboard(rows)


def screen(session, access, action):
    if action == "stats":
        return report(session, access)
    if action == "find":
        return ("<b>Найти человека</b>\nПришли @ник, Telegram ID или код YP- одним сообщением. "
                "Для почты введи /find и адрес.", keyboard([back()]))
    require_owner(access)
    if action == "audit":
        return journal(session, access)
    queue = re.fullmatch(r"applications(?::([1-9][0-9]{0,9}))?", action)
    if queue and int(queue[1] or 0) <= 2147483647:
        return applications(session, int(queue[1] or 0))
    if action == "filters":
        items = [button(label, f"list:{key}:0") for key, label in SEGMENTS.items()]
        return "<b>Какие регистрации показать?</b>", keyboard(
            [items[i:i + 2] for i in range(0, len(items), 2)] + [back()])
    match = re.fullmatch(r"(?:list|user:([1-9][0-9]{0,9})):([a-z]+):(-?[0-9]{1,10})", action)
    if not match or match[2] not in SEGMENTS or max(abs(int(match[3])), int(match[1] or 0)) > 2147483647:
        raise ServiceError(400, "Кнопка устарела. Открой /start")
    if match[1]:
        return profile(session, access, session.get(User, int(match[1])), f"list:{match[2]}:{match[3]}")
    return registrations(session, access, match[2], int(match[3]))
