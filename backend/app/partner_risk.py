"""Use only provider-reported payment data. The caller holds the partner lock."""

import hmac
import re
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Partner, PartnerAccrual, PartnerPayerSignal

PAYER_FIELDS = ("card", "pan", "phone", "account", "requisites")
PAYOUT_MATCH = "Реквизиты вывода совпали с данными оплаты"
SHARED_PAYER = "Оплата за нескольких разных учеников"


def _number(raw) -> str:
    if type(raw) not in (str, int):
        return ""
    digits = re.sub(r"[() +\s-]", "", str(raw))
    if not digits.isascii() or not digits.isdigit():
        return ""
    if len(digits) == 10:
        return "7" + digits
    if len(digits) == 11:
        return "7" + digits[1:] if digits.startswith("8") else digits
    return digits if 16 <= len(digits) <= 19 else ""


def _tag(partner_id: int, value) -> str:
    number = _number(value)
    secret = get_settings().app_secret
    if not number or not secret:
        return ""
    return hmac.digest(secret.encode(), f"yappo/partner-payer/v1/{partner_id}/{number}".encode(), "sha256").hex()


def same_destination(partner: Partner, event: dict | None) -> bool:
    if not event or not partner.payout_requisites:
        return False
    if partner.payout_method == "ton":
        return any(event.get(k) == partner.payout_requisites for k in ("account", "requisites"))
    number = _number(partner.payout_requisites)
    return bool(number) and any(_number(event.get(k)) == number for k in PAYER_FIELDS)


def check_destination(session: Session, partner: Partner) -> bool:
    """Catch the first matching destination even when it was entered after a sale."""
    if partner.payout_method == "ton":
        return False
    tag = _tag(partner.id, partner.payout_requisites)
    if not tag:
        return False
    matches = session.scalars(
        select(PartnerPayerSignal).join(PartnerAccrual).where(
            PartnerAccrual.partner_id == partner.id, PartnerAccrual.status != "cancelled",
            PartnerPayerSignal.tag == tag, PartnerPayerSignal.flagged.is_(False),
        )
    ).all()
    for signal in matches:
        signal.flagged = True
    return bool(matches)


def record_payer(session: Session, partner: Partner, row: PartnerAccrual,
                 event: dict | None, now: datetime) -> str:
    """Uncertain matches go to review. Never deduct a commission or penalise a renewal."""
    if not event:
        return ""
    tags = {_tag(partner.id, event.get(k)) for k in PAYER_FIELDS} - {""}
    if not tags:
        return ""
    tags.difference_update(session.scalars(select(PartnerPayerSignal.tag).where(
        PartnerPayerSignal.accrual_id == row.id)))
    if not tags:
        return ""
    destination = _tag(partner.id, partner.payout_requisites) if partner.payout_method != "ton" else ""
    reason = ""
    for tag in tags:
        signal = PartnerPayerSignal(accrual_id=row.id, tag=tag, flagged=tag == destination)
        if tag == destination:
            reason = PAYOUT_MATCH
        elif not reason:
            # Only a new distinct buyer can trigger a review, even when
            # the same receipt is delivered again or one buyer renews often.
            buyers = set(session.scalars(
                select(PartnerAccrual.user_id).join(PartnerPayerSignal).where(
                    PartnerPayerSignal.tag == tag, PartnerAccrual.partner_id == partner.id,
                    PartnerAccrual.status != "cancelled",
                    PartnerAccrual.created_at >= now - timedelta(days=14),
                ).distinct()
            ))
            if row.user_id not in buyers and len(buyers) >= 2:
                reason = SHARED_PAYER
        session.add(signal)
    return reason
