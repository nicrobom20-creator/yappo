"""Telegram Stars invoices. Card and SBP stay on the RollyPay path."""

import contextvars
import hashlib
import logging
from decimal import Decimal, InvalidOperation
from contextlib import contextmanager
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.locking import locked_row

from app.clock import naive_utc
from app.config import Settings, get_settings
from app.gamification import extend_premium
from app.models import Payment, PaymentEvent, User
from app.payments import new_order_id, revoke_paid_access
from app.referrals import grant_paid_referral
from app.services import ServiceError, is_real_telegram

logger = logging.getLogger("yappo.stars")

SUBSCRIPTION_PERIOD = 2_592_000
_raw_update: contextvars.ContextVar[dict | None] = contextvars.ContextVar("stars_raw_update", default=None)


@contextmanager
def bind_raw_update(data: dict):
    token = _raw_update.set(data)
    try:
        yield
    finally:
        _raw_update.reset(token)


def raw_update() -> dict:
    return _raw_update.get() or {}


def stars_prices(settings: Settings | None = None) -> dict[str, int]:
    settings = settings or get_settings()
    return {"month": int(settings.stars_price_month), "year": int(settings.stars_price_year)}


def stars_amount(plan: str, settings: Settings | None = None) -> int:
    prices = stars_prices(settings)
    if plan not in prices:
        raise ServiceError(400, "Неизвестный тариф")
    amount = prices[plan]
    if amount < 1 or amount > 10000:
        raise ServiceError(400, "Некорректная цена в Stars")
    return amount


def _plan_days(plan: str, settings: Settings) -> int:
    if plan == "year":
        return int(settings.premium_year_days)
    return int(settings.premium_month_days)


def _naive_unix(stamp: int) -> datetime:
    return datetime.fromtimestamp(int(stamp), timezone.utc).replace(tzinfo=None)


async def telegram_api(token: str, method: str, payload: dict) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json=payload)
    except httpx.HTTPError as error:
        raise ServiceError(502, "Telegram не ответил. Попробуй ещё раз.") from error
    try:
        data = response.json() if response.content else {}
    except ValueError:
        data = {}
    if response.status_code >= 400 or not data.get("ok"):
        detail = str(data.get("description") or "Telegram не принял запрос")
        raise ServiceError(502, detail[:200])
    return data


async def create_stars_invoice(session: Session, user: User, plan: str) -> tuple[str, str]:
    """Create a pending Stars invoice and return the Telegram link and order ID. Does not grant Premium."""
    settings = get_settings()
    if plan not in {"month", "year", "gift"}:
        raise ServiceError(400, "Неизвестный тариф")
    if not is_real_telegram(user):
        raise ServiceError(400, "Оплата Stars доступна в Telegram")
    if not (settings.bot_token or "").strip():
        raise ServiceError(503, "Оплата Stars сейчас недоступна")
    priced = "month" if plan == "gift" else plan
    amount = stars_amount(priced, settings)
    from app.engagement import new_gift_code

    payment = Payment(
        user_id=user.id,
        order_id=new_order_id(user.id, plan),
        plan=plan,
        amount=str(amount),
        currency="XTR",
        status="pending",
        is_test=False,
        days=_plan_days(priced, settings),
        method="stars",
        gift_code=new_gift_code() if plan == "gift" else "",
    )
    session.add(payment)
    session.commit()
    if plan == "year":
        title = "Yappo Premium · год"
        description = "Год Premium одним платежом, без автопродления."
    elif plan == "gift":
        title = "Premium в подарок"
        description = "Месяц Premium для друга. После оплаты придёт ссылка."
    else:
        title = "Yappo Premium · месяц"
        description = "Месяц Premium. Подписка сама продлевается каждые 30 дней."
    body = {
        "title": title[:32],
        "description": description[:255],
        "payload": payment.order_id,
        "provider_token": "",
        "currency": "XTR",
        "prices": [{"label": title[:32], "amount": amount}],
    }
    if plan == "month":
        body["subscription_period"] = SUBSCRIPTION_PERIOD
    try:
        data = await telegram_api(settings.bot_token, "createInvoiceLink", body)
    except ServiceError:
        payment.status = "error"
        session.commit()
        raise
    link = str(data.get("result") or "")
    if not link:
        payment.status = "error"
        session.commit()
        raise ServiceError(502, "Telegram не вернул ссылку на счёт")
    payment.pay_url = link
    session.commit()
    return link, payment.order_id


def _matches_stars(payment: Payment, amount: int) -> bool:
    try:
        return (payment.currency == "XTR" and type(amount) is int and amount > 0
                and Decimal(payment.amount) == amount)
    except (InvalidOperation, ValueError, TypeError):
        return False


def _stars_invoice(payment: Payment) -> bool:
    # Renewal rows are accounting entries, never payloads issued to Telegram.
    return (payment.method == "stars" and not payment.is_test
            and payment.plan in {"month", "year", "gift"} and not payment.order_id.startswith("ysr_"))


def validate_stars_pre_checkout(
    session: Session,
    *,
    telegram_id: int,
    currency: str,
    total_amount: int,
    payload: str,
) -> tuple[bool, str]:
    """Accept only our Stars invoice, for the account that opened it, at the stored price."""
    if str(currency or "").upper() != "XTR":
        return False, "Оплата только в Stars"
    payment = session.scalar(select(Payment).where(Payment.order_id == str(payload or "")))
    if payment is None or not _stars_invoice(payment):
        return False, "Счёт не найден. Открой оплату ещё раз."
    if payment.status != "pending" and not (payment.status == "paid" and payment.plan == "month"):
        return False, "Этот счёт уже закрыт. Открой оплату ещё раз."
    owner = session.get(User, payment.user_id)
    if owner is None or not is_real_telegram(owner) or owner.telegram_id != telegram_id:
        return False, "Этот счёт выставлен другому аккаунту"
    if not _matches_stars(payment, total_amount):
        return False, "Сумма не сходится"
    return True, ""


def _grant(user: User, now: datetime, days: int, expiration: int | None) -> datetime | None:
    if expiration:
        exp = _naive_unix(expiration)
        current = user.premium_until
        user.premium_until = exp if current is None or exp > current else current
        return exp
    user.premium_until = extend_premium(user.premium_until, days, now)
    return None


def apply_stars_success(
    session: Session,
    *,
    telegram_id: int,
    charge_id: str,
    payload: str,
    total_amount: int,
    currency: str,
    is_recurring: bool = False,
    is_first_recurring: bool = False,
    expiration: int | None = None,
    now: datetime | None = None,
) -> str:
    """Grant Premium and commit before returning, so a following /api/me poll sees it.

    The same telegram_payment_charge_id is a no-op. A later charge on the same
    invoice is a renewal: access runs to subscription_expiration_date.
    """
    charge_id = str(charge_id or "").strip()
    if not charge_id or len(charge_id) > 128:
        return "rejected"
    now_n = naive_utc(now)
    if str(currency or "").upper() != "XTR":
        logger.error("stars currency rejected")
        return "rejected"
    original = locked_row(session, Payment, Payment.order_id == str(payload or ""))
    if original is None or not _stars_invoice(original):
        return "rejected"
    if session.scalar(select(PaymentEvent.id).where(PaymentEvent.dedupe_key == f"stars-refund:{charge_id}")):
        return "duplicate"
    if session.scalar(select(Payment.id).where(Payment.charge_id == charge_id)):
        return "duplicate"
    owner = locked_row(session, User, User.id == original.user_id)
    if owner is None or not is_real_telegram(owner) or owner.telegram_id != telegram_id:
        logger.error("stars user rejected")
        return "rejected"
    if not _matches_stars(original, total_amount):
        logger.error("stars amount rejected")
        return "rejected"

    recurring = bool(is_recurring or is_first_recurring or expiration)
    if original.status != "pending" and not (
        original.status in {"paid", "refunded"} and original.charge_id and original.plan == "month" and recurring
    ):
        return "rejected"
    if original.charge_id and original.charge_id != charge_id:
        payment = Payment(
            user_id=original.user_id,
            order_id="ysr_" + hashlib.sha256(charge_id.encode()).hexdigest()[:16],
            plan=original.plan,
            amount=original.amount,
            currency="XTR",
            status="paid",
            is_test=False,
            days=original.days,
            method="stars",
            charge_id=charge_id,
            recurring=recurring,
        )
        session.add(payment)
    else:
        payment = original
        payment.charge_id = charge_id
        payment.recurring = recurring
    if (payment.plan or "") == "gift":
        until = None
    else:
        until = _grant(owner, now_n, payment.days, int(expiration) if expiration else None)
    payment.subscription_until = until
    payment.status = "paid"
    payment.premium_applied = True
    payment.paid_at = now_n
    payment.payment_id = charge_id[:80]
    if (payment.plan or "") != "gift":
        grant_paid_referral(session, owner, now_n)
    from app.partners import accrue_for_payment

    accrue_for_payment(session, payment, owner, now=now_n)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return "duplicate"
    return "ok"


def apply_stars_refund(session: Session, *, charge_id: str, telegram_id: int, now: datetime | None = None,
                       receipt: dict | None = None) -> str:
    """Take back the days from one Stars charge. A second refund of the same charge does nothing."""
    charge_id = str(charge_id or "").strip()
    if not charge_id or len(charge_id) > 128:
        return "rejected"
    invoice = None
    if receipt is not None:
        # Serialize with apply_stars_success even when this charge has not yet
        # arrived. A subscription's renewal uses the original invoice payload.
        invoice = locked_row(session, Payment, Payment.order_id == str(receipt.get("invoice_payload") or ""))
        if (invoice is None or not _stars_invoice(invoice) or receipt.get("currency") != "XTR"
                or not _matches_stars(invoice, receipt.get("total_amount"))
                or receipt.get("telegram_payment_charge_id") != charge_id):
            return "rejected"
    payment = locked_row(session, Payment, Payment.charge_id == charge_id)
    if payment is None and invoice is None:
        return "unknown"
    if payment is not None:
        if payment.method != "stars" or payment.is_test:
            return "rejected"
        if invoice is not None and (
            payment.user_id != invoice.user_id or payment.plan != invoice.plan
            or not _matches_stars(payment, receipt.get("total_amount"))
            or (payment.id != invoice.id and not payment.order_id.startswith("ysr_"))
        ):
            return "rejected"
    reference = payment or invoice
    owner = locked_row(session, User, User.id == reference.user_id)
    if owner is None or not is_real_telegram(owner) or owner.telegram_id != telegram_id:
        return "rejected"
    if payment is not None and (payment.status == "refunded" or not payment.premium_applied):
        return "duplicate"
    dedupe = f"stars-refund:{charge_id}"
    if session.scalar(select(PaymentEvent.id).where(PaymentEvent.dedupe_key == dedupe)):
        return "duplicate"
    try:
        with session.begin_nested():
            session.add(PaymentEvent(dedupe_key=dedupe, order_id=reference.order_id, event_type="stars.refund"))
            session.flush()
    except IntegrityError:
        if session.scalar(select(PaymentEvent.id).where(PaymentEvent.dedupe_key == dedupe)):
            return "duplicate"
        raise
    if payment is None:
        # No grant exists for this charge. Preserve the reversal, without
        # revoking the original payment or any previous subscription period.
        session.commit()
        return "ok"
    now_n = naive_utc(now)
    holder = owner
    if (payment.plan or "") == "gift":
        holder = locked_row(session, User, User.id == payment.gift_claimed_by) if payment.gift_claimed_by else None
    if holder is not None:
        revoke_paid_access(session, holder, payment, now_n)
    payment.status = "refunded"
    payment.premium_applied = False
    from app.partners import cancel_accrual

    cancel_accrual(session, payment.order_id, now_n)
    session.commit()
    return "ok"


async def refund_stars_charge(session: Session, charge_id: str) -> str:
    """Admin refund through refundStarPayment, then revoke on our side."""
    charge_id = str(charge_id or "").strip()
    payment = session.scalar(select(Payment).where(Payment.charge_id == charge_id))
    if payment is None or (payment.method or "") != "stars":
        raise ServiceError(404, "Платёж Stars не найден")
    owner = session.get(User, payment.user_id)
    if owner is None or not is_real_telegram(owner):
        raise ServiceError(400, "У платежа нет аккаунта Telegram")
    settings = get_settings()
    if not (settings.bot_token or "").strip():
        raise ServiceError(503, "BOT_TOKEN не задан")
    await telegram_api(
        settings.bot_token,
        "refundStarPayment",
        {"user_id": int(owner.telegram_id), "telegram_payment_charge_id": charge_id},
    )
    return apply_stars_refund(session, charge_id=charge_id, telegram_id=int(owner.telegram_id))
