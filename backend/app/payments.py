import logging
import uuid
from urllib.parse import urlencode
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.locking import locked_row

from app.clock import naive_utc
from app.config import Settings
from app.gamification import extend_premium
from app.models import Payment, PaymentEvent, User
from app.referrals import grant_paid_referral

logger = logging.getLogger("yappo.payments")


def money(value: str | int | float | Decimal) -> Decimal:
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise ValueError("bad amount")
        return amount.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("bad amount") from None


def new_order_id(user_id: int, plan: str) -> str:
    return f"yp_{user_id}_{plan}_{uuid.uuid4().hex[:12]}"


def telegram_return_url(settings: Settings, payload: str) -> str:
    """Where RollyPay sends the buyer. No Mini App short name is registered, so this is the bot deep link."""
    username = (settings.bot_username or "YappoLang_Bot").lstrip("@")
    short = (settings.webapp_short_name or "").strip().strip("/")
    if short:
        return f"https://t.me/{username}/{short}?startapp={payload}"
    return f"https://t.me/{username}?start={payload}"


def plan_terms(settings: Settings, plan: str) -> tuple[str, int]:
    if plan == "year":
        return settings.premium_year_rub, settings.premium_year_days
    if plan in {"month", "gift"}:
        return settings.premium_month_rub, settings.premium_month_days
    raise ValueError("unknown plan")


def create_local_payment(session: Session, user: User, plan: str, settings: Settings) -> Payment:
    amount, days = plan_terms(settings, plan)
    amount_s = str(money(amount))
    payment = Payment(
        user_id=user.id,
        order_id=new_order_id(user.id, plan),
        plan=plan,
        amount=amount_s,
        currency="RUB",
        status="pending",
        is_test=bool(settings.rollypay_test),
        days=days,
    )
    session.add(payment)
    session.flush()
    return payment


async def create_rollypay_payment(payment: Payment, user: User, settings: Settings, *, web_return: bool = False) -> dict:
    def redirect(success: bool) -> str:
        if not web_return:
            return telegram_return_url(settings, "paid" if success else "fail")
        path = "/gift" if payment.plan == "gift" else "/premium"
        query = urlencode({"paid": int(success), "order_id": payment.order_id})
        return f"{settings.webapp_url.rstrip('/')}{path}?{query}"

    if payment.plan == "year":
        description = "Yappo Premium · год"
    elif payment.plan == "gift":
        description = "Yappo Premium в подарок · месяц"
    else:
        description = "Yappo Premium · месяц"
    payload = {
        "amount": payment.amount,
        "payment_currency": "RUB",
        "order_id": payment.order_id,
        "description": description,
        "customer_id": str(user.telegram_id or user.id),
        "callback_url": settings.public_base_url.rstrip("/") + "/webhooks/rollypay",
        "success_redirect_url": redirect(True),
        "fail_redirect_url": redirect(False),
        "metadata": {"user_id": user.id, "plan": payment.plan},
    }
    if settings.rollypay_test:
        payload["test"] = True
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": settings.rollypay_api_key,
        "X-Nonce": str(uuid.uuid4()),
    }
    url = settings.rollypay_api_url.rstrip("/") + "/api/v1/payments"
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(url, json=payload, headers=headers)
    data = response.json() if response.content else {}
    if response.status_code >= 400:
        detail = data.get("error") or data.get("message") or response.text or "payment failed"
        raise RuntimeError(str(detail))
    return data


def rollypay_headers(settings: Settings) -> dict:
    return {
        "Accept": "application/json",
        "X-API-Key": settings.rollypay_api_key,
        "X-Nonce": str(uuid.uuid4()),
    }


async def fetch_rollypay_payment(payment_id: str, settings: Settings) -> dict:
    """GET /api/v1/payments/{paymentID}. Docs: status, amount, payment_currency, order_id."""
    url = settings.rollypay_api_url.rstrip("/") + "/api/v1/payments/" + payment_id
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.get(url, headers=rollypay_headers(settings))
    data = response.json() if response.content else {}
    if response.status_code >= 400:
        detail = data.get("error") or data.get("message") or "payment status failed"
        raise RuntimeError(str(detail))
    return data if isinstance(data, dict) else {}


_PAID_STATUSES = {"paid", "success", "succeeded", "completed", "complete"}
_STATUS_EVENT = {
    "expired": "payment.expired",
    "canceled": "payment.canceled",
    "cancelled": "payment.canceled",
    "refunded": "payment.refunded",
    "chargeback": "payment.chargeback",
}


def _status_environment(body: dict) -> str:
    value = body.get("environment")
    return "" if value is None else str(value).strip().lower()


def status_markers_absent(body: dict) -> bool:
    """True when RollyPay sent neither a test flag nor an environment."""
    return body.get("test") is None and not _status_environment(body)


def payment_is_test(body: dict, payment: Payment) -> bool | None:
    """A missing marker is distinct from malformed or contradictory evidence."""
    flag = body.get("test")
    if flag is not None and not isinstance(flag, bool):
        return None
    environment = _status_environment(body)
    if environment in {"test", "sandbox", "testing"}:
        return True if flag is not False else None
    if environment in {"live", "prod", "production", "real"}:
        return False if flag is not True else None
    if environment:
        return None
    return flag if flag is not None else bool(payment.is_test)


def _matches_amount(value, payment: Payment) -> bool:
    # Never round a provider amount up to the invoiced price.
    try:
        incoming, expected = Decimal(str(value)), Decimal(str(payment.amount))
        return incoming.is_finite() and expected.is_finite() and incoming == expected and incoming > 0
    except (InvalidOperation, ValueError):
        return False


def event_from_status(body: dict, payment: Payment) -> dict | None:
    """Turn a GET payment body into the same event shape the webhook applies.

    Amount and currency must come from RollyPay. A missing field is not filled
    in from our row, so a partial response cannot grant Premium.
    """
    from app.config import get_settings

    status = str(body.get("status") or "").lower()
    event_type = "payment.paid" if status in _PAID_STATUSES else _STATUS_EVENT.get(status)
    if not event_type or body.get("amount") is None:
        return None
    currency = body.get("currency") or body.get("payment_currency")
    if not currency:
        return None
    incoming_order = str(body.get("order_id") or "")
    incoming_id = str(body.get("payment_id") or "")
    if incoming_id and payment.payment_id and incoming_id != payment.payment_id:
        return None
    if status_markers_absent(body):
        amount_ok = _matches_amount(body.get("amount"), payment)
        currency_ok = str(currency).upper() == payment.currency.upper()
        order_ok = bool(incoming_order) and incoming_order == payment.order_id
        mode_ok = bool(payment.is_test) == bool(get_settings().rollypay_test)
        logger.warning(
            "payment status omitted test and environment order_id=%s mode_ok=%s amount_ok=%s currency_ok=%s order_ok=%s",
            payment.order_id,
            mode_ok,
            amount_ok,
            currency_ok,
            order_ok,
        )
        if not (mode_ok and amount_ok and currency_ok and order_ok):
            return None
        test_flag = bool(payment.is_test)
    else:
        if incoming_order:
            if incoming_order != payment.order_id:
                return None
        elif not incoming_id or incoming_id != payment.payment_id:
            # Never manufacture both references from the local order.
            return None
        test_flag = payment_is_test(body, payment)
        if test_flag is None or test_flag != bool(payment.is_test):
            return None
    event = {
        "event_type": event_type,
        "payment_id": incoming_id or payment.payment_id or "",
        "order_id": payment.order_id,
        "amount": body.get("amount"),
        "currency": currency,
        "test": test_flag,
    }
    if event_type == "payment.paid":
        # A status poll may settle before the webhook. Feed the same fee and
        # self-purchase checks in memory only. Never persist or log the body.
        for field in ("fee", "commission", "fee_amount", "card", "pan", "phone", "account", "requisites"):
            if type(body.get(field)) in (str, int, float, Decimal):
                event[field] = body[field]
    return event


def _event_type(event: dict) -> str:
    return str(event.get("event_type") or event.get("event") or "")


def revoke_paid_access(session: Session, holder: User, payment: Payment, now: datetime) -> None:
    """Revoke one order under the holder lock, preserving other paid coverage.

    Stars renewals set an absolute expiry. A month inside a prepaid year
    may have added zero days. Replay the remaining confirmed grants to set
    a lower bound. Refunding a purchase can never extend the current expiry.
    """
    current = holder.premium_until
    if not payment.premium_applied or current is None or current <= now:
        return
    remaining = session.execute(
        select(Payment.paid_at, Payment.subscription_until, Payment.days)
        .where(
            Payment.id != payment.id,
            Payment.status == "paid",
            Payment.premium_applied.is_(True),
            Payment.paid_at.is_not(None),
            or_(
                (Payment.user_id == holder.id) & (Payment.plan != "gift"),
                (Payment.gift_claimed_by == holder.id) & (Payment.plan == "gift"),
            ),
        )
        .order_by(Payment.paid_at, Payment.id)
    )
    covered_until = None
    for paid_at, expires, days in remaining:
        if expires is not None:
            covered_until = expires if covered_until is None else max(covered_until, expires)
        else:
            # For older gifts the purchase time is the earliest possible claim.
            covered_until = extend_premium(covered_until, days, paid_at)
    revised = current - timedelta(days=payment.days or 0)
    holder.premium_until = min(current, max(now, revised, covered_until or now))


def apply_payment_event(session: Session, event: dict, *, now: datetime | None = None) -> str:
    """Apply a verified RollyPay webhook. Premium changes only on payment.paid.

    Returns a short status: ok, duplicate, unknown_order, amount_mismatch,
    currency_mismatch, test_mismatch, ignored.
    """
    now = naive_utc(now)
    event_type = _event_type(event)
    order_id = str(event.get("order_id") or "")
    payment = locked_row(session, Payment, Payment.order_id == order_id)
    if payment is None:
        return "unknown_order"

    if not _matches_amount(event.get("amount"), payment):
        return "amount_mismatch"

    currency = str(event.get("currency") or event.get("payment_currency") or "RUB").upper()
    if currency != payment.currency.upper():
        return "currency_mismatch"

    if not isinstance(event.get("test"), bool) or payment_is_test(event, payment) != bool(payment.is_test):
        return "test_mismatch"

    provider_id = str(event.get("payment_id") or "")
    if payment.method != "rollypay" or (payment.payment_id and provider_id and provider_id != payment.payment_id):
        return "ignored"
    if event_type not in _STATUS_EVENT.values() and event_type != "payment.paid":
        return "ignored"
    if provider_id and not payment.payment_id:
        # A webhook may race checkout creation. Bind an ID only if it does
        # not already belong to a different RollyPay order.
        bound = session.scalar(select(Payment.id).where(
            Payment.method == "rollypay", Payment.payment_id == provider_id, Payment.id != payment.id,
        ).limit(1))
        if bound is not None:
            return "ignored"
    dedupe = f"{provider_id or order_id}:{event_type}"
    existing = session.scalar(select(PaymentEvent).where(PaymentEvent.dedupe_key == dedupe))
    if (event_type == "payment.paid" and payment.status == "paid"
            and (existing is None or existing.order_id == payment.order_id)):
        from app.partners import confirm_provider_fee

        confirm_provider_fee(session, payment, event, now)
    if existing is not None:
        return "duplicate"

    if event_type == "payment.paid" and session.get(User, payment.user_id) is None:
        return "unknown_order"

    session.add(PaymentEvent(dedupe_key=dedupe, order_id=order_id, event_type=event_type))
    if provider_id:
        payment.payment_id = provider_id

    if event_type == "payment.paid":
        if payment.status in {"refunded", "chargeback"}:
            return "ignored"
        if payment.status != "paid":
            user = locked_row(session, User, User.id == payment.user_id)
            if user is None:
                return "unknown_order"
            if (payment.plan or "") == "gift":
                if not payment.gift_code:
                    from app.engagement import new_gift_code

                    payment.gift_code = new_gift_code()
            else:
                user.premium_until = extend_premium(user.premium_until, payment.days, now)
                grant_paid_referral(session, user, now)
            payment.status = "paid"
            payment.premium_applied = True
            payment.paid_at = now
            from app.partners import accrue_for_payment

            accrue_for_payment(session, payment, user, event=event, now=now)
        return "ok"

    if event_type in {"payment.canceled", "payment.expired"} and payment.status == "pending":
        payment.status = "canceled" if event_type.endswith("canceled") else "expired"
        return "ok"

    if event_type in {"payment.refunded", "payment.chargeback"}:
        if payment.status in {"refunded", "chargeback"}:
            return "ignored"
        holder_id = payment.gift_claimed_by if (payment.plan or "") == "gift" and payment.gift_claimed_by else payment.user_id
        if (payment.plan or "") == "gift" and not payment.gift_claimed_by:
            holder_id = None
        user = locked_row(session, User, User.id == holder_id) if holder_id else None
        if user is not None:
            revoke_paid_access(session, user, payment, now)
        payment.status = "refunded" if event_type.endswith("refunded") else "chargeback"
        payment.premium_applied = False
        from app.partners import cancel_accrual

        cancel_accrual(session, payment.order_id, now)
        return "ok"

    return "ignored"


def _log_reconcile(payment: Payment, rollypay_status: str, result: str) -> None:
    logger.info(
        "payment reconcile payment_id=%s order_id=%s rollypay_status=%s result=%s",
        payment.payment_id or "",
        payment.order_id,
        rollypay_status or "",
        result,
    )


async def reconcile_payment(session: Session, payment: Payment, settings: Settings) -> str:
    """Ask RollyPay for the current status and apply it once. Pending stays pending."""
    if not payment.payment_id or payment.payment_id.startswith("demo_"):
        outcome = "pending" if payment.status == "pending" else payment.status
        _log_reconcile(payment, "", outcome)
        return outcome
    if not settings.rollypay_api_key:
        _log_reconcile(payment, "", payment.status)
        return payment.status
    before = payment.status
    try:
        body = await fetch_rollypay_payment(payment.payment_id, settings)
    except Exception:
        _log_reconcile(payment, "", "error")
        raise
    rollypay_status = str(body.get("status") or "")
    event = event_from_status(body, payment)
    if event is None:
        _log_reconcile(payment, rollypay_status, "pending")
        return "pending"
    result = apply_payment_event(session, event)
    if result in {"ok", "duplicate", "ignored"}:
        session.commit()
    else:
        session.rollback()
    granted = result == "ok" and event["event_type"] == "payment.paid" and before != "paid"
    if granted and payment.plan != "gift":
        owner = session.get(User, payment.user_id)
        if owner is not None:
            try:
                from app.bot import notify_premium_activated

                await notify_premium_activated(owner)
            except Exception:
                logger.exception("premium notify failed")
    if result == "ok" and event["event_type"] == "payment.paid":
        _log_reconcile(payment, rollypay_status, "paid")
        return "paid"
    if result == "ok" and event["event_type"] in {"payment.canceled", "payment.expired"}:
        _log_reconcile(payment, rollypay_status, "failed")
        return "failed"
    if payment.status == "paid" or result == "duplicate":
        fresh = session.scalar(select(Payment).where(Payment.order_id == payment.order_id))
        if fresh and fresh.status == "paid":
            _log_reconcile(payment, rollypay_status, "paid")
            return "paid"
        if fresh and fresh.status in {"canceled", "expired", "refunded", "chargeback"}:
            _log_reconcile(payment, rollypay_status, "failed")
            return "failed"
    outcome = "pending" if result not in {"ok", "duplicate"} else result
    _log_reconcile(payment, rollypay_status, outcome)
    return "pending"


def pending_to_reconcile(session: Session, now: datetime, minutes: int = 30) -> list[Payment]:
    since = now - timedelta(minutes=minutes)
    rows = session.scalars(
        select(Payment).where(Payment.status == "pending", Payment.created_at >= since)
    ).all()
    return [
        row
        for row in rows
        if row.payment_id
        and not row.payment_id.startswith("demo_")
        and (row.method or "rollypay") != "stars"
    ]
