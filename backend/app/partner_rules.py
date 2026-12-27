"""Shared, read-only partner terms for the two public Telegram bots."""
from decimal import Decimal

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.config import get_settings
from app.premium_text import ru_days

RULES_CALLBACK = "partner:rules"
SUPPORT_URL = "https://t.me/vraelstudio"


def rules_button() -> InlineKeyboardButton:
    return InlineKeyboardButton(text="Правила начислений", callback_data=RULES_CALLBACK)


def _number(value: Decimal) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def rules_text() -> str:
    settings = get_settings()
    share = _number(Decimal(settings.partner_share) * 100)
    minimum = _number(Decimal(settings.partner_min_payout_rub))
    return (
        "<b>Правила начислений Yappo</b>\n\n"
        f"Ваша доля — <b>{share}% чистой выручки</b> с покупок и продлений Premium "
        "приведённого ученика без ограничения по сроку. Из суммы оплаты вычитается комиссия платёжной системы. "
        "Для Stars расчёт идёт по рублёвой цене тарифа.\n\n"
        "<b>Кому засчитают покупку</b>\n"
        "По ссылке засчитывается только первый запуск Yappo новым учеником. "
        "Просто открыть ссылку недостаточно. Другая ссылка или промокод не меняют привязку к партнёру или другу. "
        "При покупке Premium в подарок начисление получает партнёр покупателя.\n\n"
        "<b>За что не платят</b>\n"
        "• Переходы, регистрации и бесплатные бонусы по промокоду.\n"
        "• Тестовые платежи, ваши собственные покупки и оплаты с ваших реквизитов.\n"
        "• Повторное уведомление об одной оплате. Её учитываем один раз.\n\n"
        "<b>Возвраты и проверки</b>\n"
        "Если деньги вернули покупателю или банк отменил списание, снимается только комиссия за эту покупку. "
        "Если её уже выплатили, сумму вычтут из будущих начислений. "
        "Выплаты могут приостановить до ручной проверки, если замечены покупки партнёра через другие аккаунты, "
        "массовые фиктивные регистрации или частые возвраты. Совпадение данных или всплеск трафика "
        "сами по себе не доказывают накрутку. Отдельных штрафов нет.\n\n"
        f"Удержание длится {ru_days(settings.partner_hold_days)}. От {minimum} ₽ можно подать заявку. "
        "Владелец переводит деньги вручную 1-го и 15-го числа.\n\n"
        "<b>Не согласны с расчётом?</b> Напишите @vraelstudio. Укажите канал, дату и название ссылки "
        "или номер заявки. Не отправляйте пароли, коды и платёжные реквизиты."
    )


async def _reply(message: Message) -> None:
    support = InlineKeyboardButton(text="Написать в поддержку", url=SUPPORT_URL)
    await message.answer(rules_text(), parse_mode="HTML", disable_web_page_preview=True,
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=[[support]]))


async def rules_command(message: Message) -> None:
    if message.chat.type == "private" and message.from_user and message.chat.id == message.from_user.id:
        await _reply(message)


async def rules_click(query: CallbackQuery) -> None:
    await query.answer()
    message = query.message
    if isinstance(message, Message) and message.chat.type == "private" and message.chat.id == query.from_user.id:
        await _reply(message)
