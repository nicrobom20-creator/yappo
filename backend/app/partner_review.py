"""Owner-only partner review. Show only the whitelisted facts required for a decision."""
from html import escape
import re

from app.ids import DEMO_ID_BASE
from app.models import Partner, User
from app.partner_auth import email_verification_required


def _text(value: str, limit: int):
    value = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", value or "")
    return " ".join(value.split())[:limit]


def application_facts(partner: Partner, user: User | None) -> dict:
    submitted = partner.submitted_at or partner.created_at
    telegram = user is not None and 0 < user.telegram_id < DEMO_ID_BASE
    channel_url = (partner.channel_url or "").strip()
    if not re.fullmatch(r"https://t\.me/[A-Za-z][A-Za-z0-9_]{3,31}", channel_url):
        channel_url = ""
    return {
        "application_number": partner.application_number or 0,
        "submitted_at": submitted.isoformat() if submitted else "",
        "email": _text(partner.email, 255),
        "password_set": bool(partner.password_hash),
        "email_verified": bool(partner.email and partner.email_verified),
        "email_verification_required": email_verification_required(partner),
        "channel_url": channel_url,
        "promotion": _text(partner.promotion, 300),
        "username": _text(user.username, 64) if telegram else "",
        "telegram_id": user.telegram_id if telegram else None,
        "contact_telegram_id": partner.verified_telegram_id if (
            not telegram and partner.phone_verified and 0 < (partner.verified_telegram_id or 0) < DEMO_ID_BASE
        ) else None,
        "applicant": _text(user.first_name, 128) if telegram else "",
        "public_id": user.public_id or "" if user else "",
    }


def render_application(partner: Partner, user: User | None, *, repeat=False):
    from app.promo import partner_tier

    facts = application_facts(partner, user)
    version = facts["application_number"]
    title = "Повторная заявка" if repeat or version > 1 else "Партнёрская заявка"
    label = {"active": "Одобрена", "pending": "На проверке", "rejected": "Отклонена"}.get(partner.status, "Закрыта")
    when = facts["submitted_at"][:16].replace("T", " ")
    audience = f"{partner.audience:,}".replace(",", " ") if partner.audience else "Не указана"
    tier = {"micro": "до 10 тыс.", "medium": "10–50 тыс.", "large": "50–200 тыс.", "top": "200 тыс.+"}
    lines = [
        f"<b>{title} №{partner.id}</b>",
        f"{label} · {when} UTC", "",
        "<b>Канал</b>",
        escape(_text(partner.channel, 128)),
        facts["channel_url"] or "Ссылка не указана",
        f"Аудитория со слов автора · {audience}",
    ]
    if partner.audience or partner.audience_tier:
        lines.append("Категория · " + tier[partner_tier(partner)])
    lines.extend(["", "<b>Как планирует продвигать Yappo</b>",
                  escape(facts["promotion"]) or "План не указан", "", "<b>Заявитель</b>"])
    if facts["telegram_id"]:
        name = escape(facts["applicant"]) or "Без имени"
        handle = "@" + escape(facts["username"]) if facts["username"] else "Без @ника"
        lines.extend([f"{name} · {handle}", f"Telegram ID · <code>{facts['telegram_id']}</code>"])
    elif facts["contact_telegram_id"]:
        lines.extend(["Регистрация на сайте · телефон подтверждён",
                      f"Telegram ID контакта · <code>{facts['contact_telegram_id']}</code>"])
    else:
        lines.append("Регистрация на сайте · без входа через Telegram")
    if facts["public_id"]:
        lines.append("Аккаунт · <code>" + escape(facts["public_id"]) + "</code>")
    if facts["email"]:
        verified = "подтверждена" if facts["email_verified"] else "не подтверждена"
        lines.extend(["Почта · " + verified, "<code>" + escape(facts["email"]) + "</code>"])
    else:
        lines.append("Почта не указана")
    lines.append("Пароль задан" if facts["password_set"] else "Пароль не задан")
    buttons = []
    if partner.status == "pending":
        buttons = [
            [{"text": "Обновить данные", "callback_data": f"pa:view:{partner.id}:{version}"}],
            [{"text": "Одобрить", "callback_data": f"pa:ok:{partner.id}:{version}"},
             {"text": "Отклонить", "callback_data": f"pa:no:{partner.id}:{version}"}],
        ]
        if facts["email_verification_required"]:
            lines.append("Одобрение откроется после проверки кода.")
            buttons[1] = buttons[1][1:]
    return "\n".join(lines), buttons
