"""Partner program: first-touch links, 50% of net revenue, 14-day hold, manual payouts.

Fee rates live on Settings (partner_stars_fee_rate, partner_rollypay_fee_rate) so they
can be changed without editing this file. RollyPay uses the fee on the payment when
the webhook sends one; otherwise the fallback rate.
"""

import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
from sqlalchemy import event as db_event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.locking import locked_row
from app.models import AuditEntry

from app.clock import naive_utc
from app.config import Settings, get_settings
from app.ids import DEMO_ID_BASE
from app.models import (
    Partner,
    PartnerAccrual,
    PartnerClick,
    PartnerLink,
    PartnerLogin,
    PartnerPayout,
    Payment,
    User,
)
from app import partner_risk
from app.partner_risk import same_destination as _same_requisites
from app.payments import money
from app.security import secure_compare

log = logging.getLogger("yappo.partners")

FRAUD_SIGNUPS_PER_DAY = 15
FRAUD_IP_CLICKS = 8
FRAUD_REFUND_RATE = Decimal("0.40")
FRAUD_REFUND_MIN = 3
_CODE = re.compile(r"^[a-z0-9_]{3,24}$")


def _fail(status: int, detail: str):
    from app.services import ServiceError

    raise ServiceError(status, detail)


def parse_partner_code(start: str | None) -> str:
    value = (start or "").strip()
    if not value.startswith("p_"):
        return ""
    code = value[2:].strip().lower()
    if not _CODE.match(code):
        return ""
    return code


def _dec(settings: Settings, name: str) -> Decimal:
    return Decimal(str(getattr(settings, name)))


def _q(value: Decimal) -> str:
    return str(money(value))


def tariff_rub(plan: str, settings: Settings) -> Decimal:
    if plan == "year":
        return money(settings.premium_year_rub)
    return money(settings.premium_month_rub)


def economics(payment: Payment, event: dict | None, settings: Settings | None = None) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Gross, fee, net, partner share. Stars use the ruble price, not the star count."""
    settings = settings or get_settings()
    share_rate = _dec(settings, "partner_share")
    method = (payment.method or "rollypay").lower()
    if method == "stars" or (payment.currency or "").upper() == "XTR":
        gross = tariff_rub(payment.plan, settings)
        fee = money(gross * _dec(settings, "partner_stars_fee_rate"))
    else:
        gross = money(payment.amount)
        fee = _reported_fee(event, gross)
        if fee is None:
            fee = money(gross * _dec(settings, "partner_rollypay_fee_rate"))
    if fee > gross:
        fee = gross
    net = money(gross - fee)
    share = money(net * share_rate)
    return gross, fee, net, share


def _reported_fee(event: dict | None, gross: Decimal) -> Decimal | None:
    from decimal import InvalidOperation

    for key in ("fee", "commission", "fee_amount"):
        if event and event.get(key) not in (None, ""):
            try:
                # Reject impossible fees before rounding. A malformed field
                # must neither increase revenue nor erase the entire share.
                value = Decimal(str(event[key]))
                if value.is_finite() and 0 <= value <= gross:
                    return money(value)
            except (InvalidOperation, ValueError):
                continue
    return None


def _link(session: Session, code: str) -> PartnerLink | None:
    if not code:
        return None
    return session.scalar(select(PartnerLink).where(PartnerLink.code == code))


def is_self_referral(partner: Partner, user: User) -> bool:
    # User.telegram_id is unique. A separate web cabinet can also have a
    # verified Telegram contact. The notifications chat is not proof of identity.
    return bool(
        partner.user_id == user.id
        or (partner.verified_telegram_id and partner.verified_telegram_id == user.telegram_id)
        or (partner.email and user.email and partner.email.strip().lower() == user.email.strip().lower())
    )


def note_partner_start(session: Session, user: User, created: bool, start_param: str, ip: str = "") -> None:
    """Count a unique click. Attribute only a brand-new user who is not already a friend's referral."""
    code = parse_partner_code(start_param)
    if not code or user is None or not 0 < (user.telegram_id or 0) < DEMO_ID_BASE:
        return
    link = _link(session, code)
    if link is None:
        return
    partner = session.get(Partner, link.partner_id)
    if partner is None or partner.status != "active" or is_self_referral(partner, user):
        return
    _click(session, link, int(user.telegram_id or 0), ip)
    if not created or user.referred_by_id or user.partner_id:
        return
    user.partner_id = partner.id
    user.partner_link_id = link.id
    # Include this signup even if the caller temporarily suppresses autoflush.
    session.flush([user])
    _watch_signup_spike(session, partner, ip)


def _click(session: Session, link: PartnerLink, telegram_id: int, ip: str) -> None:
    if telegram_id <= 0:
        return
    exists = session.scalar(
        select(PartnerClick.id).where(PartnerClick.link_id == link.id, PartnerClick.telegram_id == telegram_id)
    )
    if exists:
        return
    try:
        with session.begin_nested():
            session.add(PartnerClick(link_id=link.id, telegram_id=telegram_id, ip=(ip or "")[:64]))
            session.flush()
    except IntegrityError:
        return
    if ip:
        since = naive_utc() - timedelta(hours=24)
        same = session.scalar(
            select(func.count()).select_from(PartnerClick).where(
                PartnerClick.link_id == link.id,
                PartnerClick.ip == ip[:64],
                PartnerClick.created_at >= since,
            )
        ) or 0
        if int(same) >= FRAUD_IP_CLICKS:
            partner = session.get(Partner, link.partner_id)
            if partner is not None:
                _freeze(partner, "Много переходов с одного адреса")


def _watch_signup_spike(session: Session, partner: Partner, ip: str) -> None:
    since = naive_utc() - timedelta(hours=24)
    signups = session.scalar(
        select(func.count()).select_from(User).where(
            User.partner_id == partner.id, User.created_at >= since, User.telegram_id < DEMO_ID_BASE
        )
    ) or 0
    if int(signups) >= FRAUD_SIGNUPS_PER_DAY:
        _freeze(partner, "Слишком много регистраций за сутки")


def _freeze(partner: Partner, note: str) -> None:
    from sqlalchemy.orm.attributes import flag_modified

    # A new signal invalidates any owner's review still open on another screen.
    partner.payout_review_id = secrets.token_hex(12)
    partner.payouts_frozen = True
    partner.fraud_note = note[:255]
    # Even when our stale instance was already frozen, an intervening
    # approval must not cause the UPDATE to omit the new freeze.
    flag_modified(partner, "payouts_frozen")
    flag_modified(partner, "fraud_note")


def resume_payouts(session: Session, partner_id: int, *, actor: int, review_id: str) -> None:
    """Release only a reviewed hold. No reservation, payment or balance is modified."""
    if actor <= 0 or actor != get_settings().owner_telegram_id:
        _fail(403, "Только для владельца")
    partner = locked_row(session, Partner, Partner.id == partner_id)
    if not partner or partner.status != "active" or not partner.payouts_frozen:
        _fail(409, "Нет активной приостановки выплат")
    if (partner.payout_review_id or "") != review_id:
        _fail(409, "Появились новые данные. Проверьте партнёра ещё раз.")
    session.add(AuditEntry(actor=actor, target=partner.id, action="partner.resume",
                           detail=(partner.fraud_note or "Ручная проверка")[:96]))
    partner.payouts_frozen = False
    partner.payout_review_id = ""
    partner.fraud_note = ""
    session.commit()


def accrue_for_payment(
    session: Session,
    payment: Payment,
    buyer: User | None,
    *,
    event: dict | None = None,
    now: datetime | None = None,
) -> str:
    """Create one accrual for a paid order. Returns ok, skip or duplicate."""
    if payment is None or buyer is None:
        return "skip"
    if payment.is_test or (payment.status or "") != "paid":
        return "skip"
    if not buyer.partner_id or (buyer.telegram_id or 0) >= DEMO_ID_BASE or payment.user_id != buyer.id:
        return "skip"
    partner = locked_row(session, Partner, Partner.id == buyer.partner_id)
    if partner is None or partner.status != "active" or is_self_referral(partner, buyer):
        return "skip"
    existing = session.scalar(select(PartnerAccrual.id).where(PartnerAccrual.order_id == payment.order_id))
    if existing:
        return "duplicate"
    if _same_requisites(partner, event):
        _freeze(partner, "Покупка с реквизитов партнёра")
        return "skip"
    settings = get_settings()
    gross, fee, net, share = economics(payment, event, settings)
    if share <= 0:
        return "skip"
    moment = naive_utc(now)
    hold_days = int(settings.partner_hold_days)
    estimated = payment.method == "rollypay" and _reported_fee(event, gross) is None
    row = PartnerAccrual(
        order_id=payment.order_id,
        partner_id=partner.id,
        link_id=buyer.partner_link_id,
        user_id=buyer.id,
        gross=_q(gross),
        fee=_q(fee),
        pending_fee_share_rate=settings.partner_share if estimated else None,
        net=_q(net),
        share=_q(share),
        status="held",
        hold_until=moment + timedelta(days=hold_days),
        created_at=moment,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError:
        return "duplicate"
    reason = partner_risk.record_payer(session, partner, row, event, moment)
    if not reason and partner.tg_chat_id and partner.tg_chat_id == buyer.telegram_id:
        reason = "Плательщик связан с чатом уведомлений партнёра"
    if reason:
        _freeze(partner, reason)
    if partner.tg_chat_id and partner.notify_sales is not False:
        session.info.setdefault("partner_sales", []).append((partner, row.share))
    return "ok"


def confirm_provider_fee(session: Session, payment: Payment, event: dict, now: datetime) -> None:
    """Settle an estimate once, under the paid order lock, without granting Premium again."""
    fee = _reported_fee(event, money(payment.amount))
    if payment.is_test or (fee is None and not any(event.get(k) for k in partner_risk.PAYER_FIELDS)):
        return
    row = session.scalar(select(PartnerAccrual).where(
        PartnerAccrual.order_id == payment.order_id, PartnerAccrual.user_id == payment.user_id,
        PartnerAccrual.status == "held",
    ).execution_options(populate_existing=True))
    if row is None:
        return
    partner = locked_row(session, Partner, Partner.id == row.partner_id)
    if partner is None:
        return
    # A webhook may complete the payer information missing from the first status poll.
    reason = partner_risk.record_payer(session, partner, row, event, now)
    if reason:
        _freeze(partner, reason)
    if fee is None or row.pending_fee_share_rate is None:
        return
    net = money(row.gross) - fee
    share = _q(net * Decimal(row.pending_fee_share_rate))
    row.pending_fee_share_rate = None
    if fee == money(row.fee):
        return
    # Funds outside the hold may have already been spent or reserved.
    # Leave them intact and flag the difference for the owner.
    released = now >= row.hold_until
    session.add(AuditEntry(actor=0, target=row.id,
                           action="commission.review" if released else "commission.fee",
                           detail=f"fee {row.fee} -> {_q(fee)}, share {row.share} -> {share}"))
    if not released:
        row.fee, row.net, row.share = _q(fee), _q(net), share


def cancel_accrual(session: Session, order_id: str, now: datetime | None = None) -> str:
    """Refund or chargeback. A payout that already left is deducted from the next available balance."""
    row = session.scalar(select(PartnerAccrual).where(PartnerAccrual.order_id == order_id))
    if row is None:
        return "missing"
    if row.status == "cancelled":
        return "duplicate"
    partner = locked_row(session, Partner, Partner.id == row.partner_id)
    row.status = "cancelled"
    session.add(AuditEntry(actor=0, action="commission.cancel", target=row.id, detail=row.share))
    if partner is not None:
        _watch_refunds(session, partner)
    return "cancelled"


def _watch_refunds(session: Session, partner: Partner) -> None:
    rows = session.scalars(select(PartnerAccrual).where(PartnerAccrual.partner_id == partner.id)).all()
    if len(rows) < FRAUD_REFUND_MIN:
        return
    cancelled = sum(1 for row in rows if row.status == "cancelled")
    if Decimal(cancelled) / Decimal(len(rows)) >= FRAUD_REFUND_RATE:
        _freeze(partner, "Много возвратов по ссылке")


def balances(session: Session, partner_id: int, now: datetime | None = None) -> dict:
    moment = naive_utc(now)
    # Read current values even if this session loaded an ORM object before
    # acquiring the partner lock. Never read recipients' bank details here.
    rows = session.execute(
        select(PartnerAccrual.status, PartnerAccrual.share, PartnerAccrual.hold_until)
        .where(PartnerAccrual.partner_id == partner_id)
    )
    held = Decimal("0")
    released = Decimal("0")
    next_at = None
    for row in rows:
        if row.status == "cancelled":
            continue
        share = money(row.share)
        if row.hold_until and row.hold_until > moment:
            held += share
            if next_at is None or row.hold_until < next_at:
                next_at = row.hold_until
        else:
            released += share
    payouts = session.execute(
        select(PartnerPayout.status, PartnerPayout.amount).where(PartnerPayout.partner_id == partner_id)
    )
    paid = Decimal("0")
    reserved = Decimal("0")
    for item in payouts:
        amount = money(item.amount)
        if item.status == "paid":
            paid += amount
        elif item.status in {"requested", "approved"}:
            reserved += amount
    available = released - paid - reserved
    debt = Decimal("0")
    if available < 0:
        debt = -available
        available = Decimal("0")
    return {
        "available": _q(available),
        "held": _q(held),
        "released": _q(released),
        "paid": _q(paid),
        "reserved": _q(reserved),
        "debt": _q(debt),
        "next_hold": next_at.isoformat() if next_at else None,
        "next_hold_label": _ru_date(next_at),
    }


def _ru_date(moment: datetime | None) -> str:
    if moment is None:
        return ""
    months = (
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    )
    return f"{moment.day} {months[moment.month - 1]}"


def apply_for_program(session: Session, user: User, channel: str, audience: int = 0, *,
                      email: str = "", password: str = "", phone: str = "", channel_url: str = "",
                      promotion: str = "", delivery: dict | None = None) -> Partner:
    from app.partner_auth import submit_application

    partner, outcome = submit_application(
        session, user, channel=channel, audience=audience, email=email, password=password, phone=phone,
        channel_url=channel_url, promotion=promotion,
    )
    if delivery is not None:
        delivery.update(outcome)
    return partner


def review_partner(session: Session, partner_id: int, *, approve: bool, actor: int,
                   now: datetime | None = None, expected_version: int | None = None) -> Partner:
    partner = locked_row(session, Partner, Partner.id == partner_id)
    if partner is None:
        _fail(404, "Заявка не найдена")
    if expected_version is not None and (partner.application_number or 1) != (expected_version or 1):
        _fail(409, "Заявка подавалась повторно. Открой последнюю версию.")
    decision = "active" if approve else "rejected"
    if partner.status == decision:
        return partner
    if partner.status != "pending":
        _fail(409, "Заявка уже рассмотрена. Обнови список.")
    from app.partner_auth import email_verification_required

    if approve and email_verification_required(partner):
        _fail(409, "Сначала заявитель должен подтвердить почту кодом. Затем обновите данные.")
    partner.status = decision
    partner.reviewed_at = naive_utc(now)
    if approve and not session.scalar(select(PartnerLink.id).where(PartnerLink.partner_id == partner.id)):
        session.add(PartnerLink(partner_id=partner.id, code=_fresh_code(session), title="Основная"))
    session.add(AuditEntry(actor=actor, action="partner." + decision, target=partner.id))
    session.commit()
    return partner


def _fresh_code(session: Session) -> str:
    for _ in range(8):
        code = secrets.token_hex(4)
        if session.scalar(select(PartnerLink.id).where(PartnerLink.code == code)) is None:
            return code
    _fail(500, "Не удалось выдать ссылку")
    return ""


def add_link(session: Session, user: User, title: str) -> PartnerLink:
    partner = _active(session, user)
    name = " ".join((title or "").split())[:80] or "Ссылка"
    row = PartnerLink(partner_id=partner.id, code=_fresh_code(session), title=name)
    session.add(row)
    session.commit()
    return row


def _active(session: Session, user: User) -> Partner:
    partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
    if partner is None or partner.status != "active":
        _fail(403, "Кабинет откроется после одобрения заявки")
    return partner


def _lock_payout_account(session: Session, user: User) -> Partner:
    # Changes to the destination and new reservations share the same lock.
    partner = locked_row(session, Partner, Partner.user_id == user.id)
    if partner is None or partner.status != "active":
        _fail(403, "Кабинет откроется после одобрения заявки")
    return partner


def _has_open_payout(session: Session, partner_id: int) -> bool:
    return session.scalar(select(PartnerPayout.id).where(
        PartnerPayout.partner_id == partner_id, PartnerPayout.status.in_(("requested", "approved"))
    ).limit(1)) is not None


def save_requisites(session: Session, user: User, method: str, requisites: str) -> Partner:
    from app.partner_auth import luhn_ok, ton_ok

    partner = _lock_payout_account(session, user)
    kind = (method or "").strip().lower()
    if kind in {"card", "sbp"}:
        kind = "rub"
    if kind not in {"rub", "ton"}:
        _fail(400, "Способ выплаты: карта или СБП, либо USDT в сети TON")
    clean = " ".join((requisites or "").split())[:255]
    if kind == "ton":
        if not ton_ok(clean):
            _fail(400, "Проверьте адрес TON. Он выглядит как EQ… или UQ…")
    else:
        digits = re.sub(r"\D", "", clean)
        if luhn_ok(digits):
            clean = digits
        elif len(digits) in {10, 11}:
            if len(digits) == 11 and digits.startswith("8"):
                digits = "7" + digits[1:]
            clean = "+" + digits
            kind = "sbp"
        else:
            _fail(400, "Нужен номер карты или телефон для СБП")
    if _has_open_payout(session, partner.id):
        _fail(400, "Реквизиты можно сменить, когда нет заявки в работе")
    partner.payout_method = kind
    partner.payout_requisites = clean
    if partner_risk.check_destination(session, partner):
        _freeze(partner, partner_risk.PAYOUT_MATCH)
    session.commit()
    return partner


def request_payout(session: Session, user: User, amount: str = "", now: datetime | None = None) -> PartnerPayout:
    partner = _lock_payout_account(session, user)
    if partner.payouts_frozen:
        _fail(403, "Выплаты на паузе: мы проверяем переходы. Напишите в поддержку.")
    if _has_open_payout(session, partner.id):
        _fail(400, "Предыдущая заявка ещё в работе")
    if not partner.payout_requisites or partner.payout_method not in {"rub", "sbp", "ton"}:
        _fail(400, "Сначала укажи, куда выводить")
    moment = naive_utc(now)
    box = balances(session, partner.id, moment)
    available = money(box["available"])
    settings = get_settings()
    minimum = money(settings.partner_min_payout_rub)
    try:
        wanted = available if not (amount or "").strip() else money(amount)
    except ValueError:
        _fail(400, "Проверь сумму выплаты")
    if wanted < minimum:
        _fail(400, f"Минимальная выплата — {_q(minimum)} ₽")
    if wanted > available:
        _fail(400, "Столько ещё не доступно к выводу")
    row = PartnerPayout(
        partner_id=partner.id,
        amount=_q(wanted),
        method=partner.payout_method,
        requisites=partner.payout_requisites,
        status="requested",
        created_at=moment,
    )
    session.add(row)
    session.flush()
    session.add(AuditEntry(actor=user.telegram_id, action="payout.request", target=row.id, detail=row.amount))
    session.commit()
    notify_owner(f"Запрос выплаты · {partner.channel} · {_q(wanted)} ₽ · {partner.payout_method}",
                 review_buttons("pp", row.id))
    return row


def _lock_open_payout(session: Session, payout_id: int) -> PartnerPayout:
    row = locked_row(session, PartnerPayout, PartnerPayout.id == payout_id)
    if row is None:
        _fail(404, "Заявка не найдена")
    if row.status not in {"requested", "approved"}:
        _fail(400, "Эта заявка уже закрыта")
    return row


def _check_payout(session: Session, row: PartnerPayout, now: datetime | None = None) -> Partner:
    # A refund or freeze can arrive after approval and before the manual transfer.
    partner = locked_row(session, Partner, Partner.id == row.partner_id)
    if partner is None or partner.status != "active" or partner.payouts_frozen:
        _fail(409, "Выплата недоступна. Проверьте статус партнёра")
    if not (row.requisites or "").strip() or row.method not in {"rub", "card", "sbp", "ton"}:
        _fail(409, "У заявки нет подходящих реквизитов")
    box = balances(session, partner.id, now)
    if money(row.amount) <= 0 or money(box["debt"]) > 0 or money(box["reserved"]) < money(row.amount):
        _fail(409, "Проверьте баланс партнёра перед выплатой")
    return partner


def payout_destination(session: Session, payout_id: int, *, actor: int) -> dict:
    """Return one approved request's immutable destination only after recording the owner access."""
    if actor <= 0 or actor != get_settings().owner_telegram_id:
        _fail(403, "Просмотреть реквизиты может только владелец")
    row = _lock_open_payout(session, payout_id)
    if row.status != "approved":
        _fail(409, "Сначала одобрите заявку")
    _check_payout(session, row)
    result = {"id": row.id, "method": row.method, "requisites": row.requisites, "amount": row.amount}
    session.add(AuditEntry(actor=actor, action="payout.destination", target=row.id))
    session.commit()
    return result


def set_payout_status(session: Session, payout_id: int, status: str, now: datetime | None = None, *, actor: int) -> PartnerPayout:
    if status not in {"approved", "rejected", "paid"}:
        _fail(400, "Неизвестный статус")
    row = _lock_open_payout(session, payout_id)
    if status == "paid" and row.status != "approved":
        _fail(409, "Сначала одобрите заявку")
    if status == "rejected":
        # A blocked or underfunded request must still be releasable.
        partner = locked_row(session, Partner, Partner.id == row.partner_id)
    else:
        partner = _check_payout(session, row, now)
    if row.status == status:
        return row
    session.add(AuditEntry(actor=actor, action="payout." + status, target=row.id,
                           detail=f"{row.status} {row.amount}"))
    row.status = status
    if status == "paid":
        row.paid_at = naive_utc(now)
    session.commit()
    notify_partner_event(session, partner, "payout", extra=status, amount=row.amount)
    return row


def issue_login(session: Session, user: User, now: datetime | None = None) -> str:
    moment = naive_utc(now)
    token = secrets.token_urlsafe(24)
    session.add(PartnerLogin(token=token, user_id=user.id, expires_at=moment + timedelta(minutes=20)))
    session.commit()
    return token


def consume_login(session: Session, token: str, now: datetime | None = None) -> User:
    row = locked_row(session, PartnerLogin, PartnerLogin.token == (token or "").strip())
    moment = naive_utc(now)
    if row is None or row.used_at is not None or row.expires_at < moment:
        _fail(401, "Ссылка для входа уже не действует. Запроси новую командой /partner")
    user = session.get(User, row.user_id)
    if user is None:
        _fail(401, "Аккаунт не найден")
    row.used_at = moment
    session.commit()
    return user


def verify_login_widget(payload: dict, bot_token: str, *, now: float | None = None) -> bool:
    """Telegram Login Widget. Secret is SHA256 of the bot token, not the WebApp secret."""
    if not bot_token or not payload:
        return False
    received = str(payload.get("hash") or "")
    if not received:
        return False
    pairs = []
    for key in sorted(payload):
        if key == "hash" or payload[key] is None:
            continue
        pairs.append(f"{key}={payload[key]}")
    check = "\n".join(pairs)
    secret = hashlib.sha256(bot_token.encode()).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not secure_compare(expected, received.lower()):
        return False
    try:
        auth_date = int(payload.get("auth_date") or 0)
    except (TypeError, ValueError):
        return False
    current = int(now if now is not None else datetime.now(timezone.utc).timestamp())
    return abs(current - auth_date) <= 86400


def review_buttons(kind: str, item_id: int) -> list:
    return [[{"text": "Одобрить", "callback_data": f"{kind}:ok:{item_id}"},
             {"text": "Отклонить", "callback_data": f"{kind}:no:{item_id}"}]]


def notify_application(partner: Partner, user: User, *, repeat=False):
    from app.partner_review import render_application
    text, buttons = render_application(partner, user, repeat=repeat)
    notify_owner(text, buttons, application=True)


def notify_owner(text: str, buttons: list | None = None, *, application=False) -> None:
    settings = get_settings()
    token = (settings.admin_bot_token or "").strip()
    # Applicant contact details belong exclusively in the owner's private chat.
    chat = int(settings.owner_telegram_id or (0 if application else settings.admin_telegram_id) or 0)
    if not token or chat <= 0:
        return
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": text if application else text[:500],
                  "protect_content": True, "link_preview_options": {"is_disabled": True},
                  **({"parse_mode": "HTML"} if application else {}),
                  **({"reply_markup": {"inline_keyboard": buttons}} if buttons else {})},
            timeout=8,
        )
        if response.status_code >= 400:
            log.warning("partner notice not delivered (HTTP %d)", response.status_code)
    except httpx.HTTPError as error:
        log.warning("partner notify failed (%s)", type(error).__name__)


def cabinet_url(token: str) -> str:
    settings = get_settings()
    base = (settings.public_base_url or settings.webapp_url or "").strip().rstrip("/")
    return f"{base}/partners/enter#token={token}"


def link_url(code: str) -> str:
    username = get_settings().bot_username.lstrip("@")
    return f"https://t.me/{username}?start=p_{code}"


def mask_requisites(method: str, raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    if method == "ton":
        if len(text) <= 10:
            return text
        return f"{text[:4]}…{text[-4:]}"
    digits = re.sub(r"\D", "", text)
    tail = digits[-4:] if len(digits) >= 4 else text[-4:]
    if text.startswith("+") or text.lower().startswith("сбп") or len(digits) >= 10:
        return f"СБП · +7 *** ***-**-{tail}"
    return f"Карта · {tail}"


def partner_view(session: Session, user: User, now: datetime | None = None) -> dict:
    from app.partner_auth import has_credentials, smtp_configured, verification_state

    moment = naive_utc(now)
    partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
    settings = get_settings()
    offer = public_offer()
    if partner is None:
        return {"status": "", "offer": offer, "has_credentials": False, "channel_url": "",
                "promotion": "", "smtp": smtp_configured()}
    box = balances(session, partner.id, moment)
    links = session.scalars(select(PartnerLink).where(PartnerLink.partner_id == partner.id).order_by(PartnerLink.id)).all()
    return {
        "status": partner.status,
        "channel": partner.channel,
        "channel_url": partner.channel_url or "",
        "promotion": partner.promotion or "",
        "has_credentials": has_credentials(partner),
        **verification_state(partner),
        "email": partner.email or "",
        "phone": partner.phone or "",
        "email_verified": bool(partner.email_verified),
        "phone_verified": bool(partner.phone_verified),
        "smtp": smtp_configured(),
        "audience": partner.audience or 0,
        "audience_tier": partner.audience_tier or "",
        "tier": _audience_tier(partner),
        "rank": _rank_view(session, partner.id),
        "notify_sales": bool(partner.notify_sales) if partner.notify_sales is not None else True,
        "tg_linked": bool(partner.tg_chat_id),
        "frozen": bool(partner.payouts_frozen),
        "fraud_note": partner.fraud_note or "",
        "payout_method": partner.payout_method or "",
        "payout_mask": mask_requisites(partner.payout_method, partner.payout_requisites),
        "balances": box,
        "links": [_link_stats(session, item, moment) for item in links],
        "offer": offer,
        "rules": {
            "share": settings.partner_share,
            "hold_days": int(settings.partner_hold_days),
            "min_payout": settings.partner_min_payout_rub,
        },
    }


def _link_stats(session: Session, link: PartnerLink, now: datetime) -> dict:
    clicks = session.scalar(select(func.count()).select_from(PartnerClick).where(PartnerClick.link_id == link.id)) or 0
    signups = session.scalar(select(func.count()).select_from(User).where(User.partner_link_id == link.id)) or 0
    accruals = session.scalars(select(PartnerAccrual).where(PartnerAccrual.link_id == link.id, PartnerAccrual.status != "cancelled")).all()
    earned = sum((money(row.share) for row in accruals), Decimal("0"))
    return {
        "id": link.id,
        "code": link.code,
        "title": link.title,
        "url": link_url(link.code),
        "clicks": int(clicks),
        "signups": int(signups),
        "purchases": len(accruals),
        "earned": _q(earned),
    }


def public_offer() -> dict:
    settings = get_settings()
    gross_month = money(settings.premium_month_rub)
    gross_year = money(settings.premium_year_rub)
    fee_rate = _dec(settings, "partner_stars_fee_rate")
    share = _dec(settings, "partner_share")
    def half(gross: Decimal) -> str:
        net = money(gross - money(gross * fee_rate))
        return _q(money(net * share))
    return {
        "bot_username": settings.bot_username.lstrip("@"),
        "share": settings.partner_share,
        "hold_days": int(settings.partner_hold_days),
        "min_payout": settings.partner_min_payout_rub,
        "month_rub": _q(gross_month),
        "year_rub": _q(gross_year),
        "month_share": half(gross_month),
        "year_share": half(gross_year),
        "stars_fee_rate": settings.partner_stars_fee_rate,
        "rollypay_fee_rate": settings.partner_rollypay_fee_rate,
    }


def dashboard(session: Session, user: User, start: datetime, end: datetime) -> dict:
    partner = _active(session, user)
    moment = naive_utc()
    view = partner_view(session, user, moment)
    rows = session.scalars(
        select(PartnerAccrual).where(
            PartnerAccrual.partner_id == partner.id,
            PartnerAccrual.created_at >= start,
            PartnerAccrual.created_at < end,
        )
    ).all()
    clicks = session.scalar(
        select(func.count()).select_from(PartnerClick).join(PartnerLink, PartnerLink.id == PartnerClick.link_id).where(
            PartnerLink.partner_id == partner.id,
            PartnerClick.created_at >= start,
            PartnerClick.created_at < end,
        )
    ) or 0
    signups = session.scalar(
        select(func.count()).select_from(User).where(
            User.partner_id == partner.id,
            User.created_at >= start,
            User.created_at < end,
        )
    ) or 0
    live = [row for row in rows if row.status != "cancelled"]
    earned = sum((money(row.share) for row in live), Decimal("0"))
    purchases = len(live)
    days = {}
    cursor = start
    while cursor < end and len(days) < 40:
        days[cursor.date().isoformat()] = Decimal("0")
        cursor += timedelta(days=1)
    for row in live:
        key = row.created_at.date().isoformat()
        if key in days:
            days[key] += money(row.share)
    prev_start = start - (end - start)
    prev_rows = session.scalars(
        select(PartnerAccrual).where(
            PartnerAccrual.partner_id == partner.id,
            PartnerAccrual.status != "cancelled",
            PartnerAccrual.created_at >= prev_start,
            PartnerAccrual.created_at < start,
        )
    ).all()
    prev = sum((money(row.share) for row in prev_rows), Decimal("0"))
    delta = None
    if prev > 0:
        delta = int(((earned - prev) / prev) * 100)
    click_n = int(clicks)
    signup_n = int(signups)
    return {
        **view,
        "period": {"start": start.date().isoformat(), "end": (end - timedelta(days=1)).date().isoformat()},
        "funnel": {
            "clicks": click_n,
            "signups": signup_n,
            "signup_rate": round(100 * signup_n / click_n, 1) if click_n else 0,
            "purchases": purchases,
            "purchase_rate": round(100 * purchases / click_n, 1) if click_n else 0,
            "click_to_purchase": round(100 * purchases / click_n, 1) if click_n else 0,
        },
        "earned_period": _q(earned),
        "earned_delta": delta,
        "series": [{"day": day, "amount": _q(amount)} for day, amount in days.items()],
    }


def admin_snapshot(session: Session, now: datetime | None = None) -> dict:
    from app.partner_review import application_facts
    from sqlalchemy.orm import load_only

    def admin_mask(method: str, raw: str) -> str:
        # Keep the method tied to this request. A card also has >= 10 digits.
        value = (raw or "").strip()
        if method == "ton":
            return f"TON · {mask_requisites(method, value)}" if len(value) > 10 else ""
        digits = re.sub(r"\D", "", value)
        if len(digits) < 10:
            return ""
        if method == "sbp" or len(digits) in {10, 11}:
            return f"СБП · •••• {digits[-4:]}"
        return f"Карта · •••• {digits[-4:]}"

    moment = naive_utc(now)
    partners = session.execute(
        select(Partner, User).options(load_only(User.id, User.username, User.public_id, User.first_name, User.telegram_id))
        .outerjoin(User, User.id == Partner.user_id).order_by(Partner.id.desc())
    ).all()
    counts = dict(session.execute(
        select(User.partner_id, func.count()).where(User.partner_id.is_not(None)).group_by(User.partner_id)
    ).all())
    channels = {partner.id: partner.channel for partner, _ in partners}
    payout_blocks = {}
    rows = []
    revenue = Decimal("0")
    owed = Decimal("0")
    held = Decimal("0")
    for partner, user in partners:
        box = balances(session, partner.id, moment)
        gross = session.scalars(
            select(PartnerAccrual).where(PartnerAccrual.partner_id == partner.id, PartnerAccrual.status != "cancelled")
        ).all()
        gross_sum = sum((money(item.gross) for item in gross), Decimal("0"))
        revenue += gross_sum
        outstanding = max(Decimal("0"), money(box["released"]) - money(box["paid"]))
        owed += outstanding
        if partner.payouts_frozen or partner.status != "active":
            payout_blocks[partner.id] = "Выплаты приостановлены"
        elif money(box["debt"]) > 0:
            payout_blocks[partner.id] = f"После возврата не хватает {box['debt']} ₽. Пересмотрите заявку."
        held += money(box["held"])
        rows.append({
            "id": partner.id,
            "channel": partner.channel,
            **application_facts(partner, user),
            "audience_tier": partner.audience_tier or "",
            "tier": _audience_tier(partner),
            "audience": partner.audience or 0,
            "status": partner.status,
            "frozen": bool(partner.payouts_frozen),
            "payout_review_id": partner.payout_review_id or "",
            "fraud_note": partner.fraud_note or "",
            "signups": counts.get(partner.id, 0),
            "purchases": len(gross),
            "revenue": _q(gross_sum),
            "owed": _q(outstanding),
            "reserved": box["reserved"],
            "debt": box["debt"],
            "held": box["held"],
            "method": partner.payout_method or "",
            "mask": admin_mask(partner.payout_method, partner.payout_requisites),
        })
    # Limit history only. Both requested and approved payouts reserve funds
    # until closed, even if a newer batch has already been paid.
    open_statuses = ("requested", "approved")
    is_open = PartnerPayout.status.in_(open_statuses)
    recent_closed = select(PartnerPayout.id).where(~is_open).order_by(PartnerPayout.id.desc()).limit(40)
    payouts = session.scalars(
        select(PartnerPayout).where(is_open | PartnerPayout.id.in_(recent_closed))
        .order_by(is_open.desc(), PartnerPayout.id.desc())
    ).all()
    payout_rows = []
    for item in payouts:
        payout_rows.append({
            "id": item.id,
            "channel": channels.get(item.partner_id, ""),
            "amount": item.amount,
            "method": item.method,
            "mask": admin_mask(item.method, item.requisites),
            "blocked": payout_blocks.get(item.partner_id, "") if item.status in open_statuses else "",
            "status": item.status,
            "created_at": item.created_at.isoformat() if item.created_at else "",
            "paid_at": item.paid_at.date().isoformat() if item.paid_at else "",
        })
    pending = sum(1 for row in rows if row["status"] == "pending")
    active = sum(1 for row in rows if row["status"] == "active")
    open_payouts = sum(1 for item in payouts if item.status in open_statuses)
    settings = get_settings()
    return {
        "summary": {
            "active": active,
            "pending": pending,
            "revenue": _q(revenue),
            "owed": _q(owed),
            "held": _q(held),
            "payout_requests": open_payouts,
        },
        "rules": {
            "share": settings.partner_share,
            "hold_days": int(settings.partner_hold_days),
            "min_payout": settings.partner_min_payout_rub,
            "stars_fee_rate": settings.partner_stars_fee_rate,
            "rollypay_fee_rate": settings.partner_rollypay_fee_rate,
        },
        "partners": rows,
        "payouts": payout_rows,
    }


def _audience_tier(partner: Partner) -> str:
    from app.promo import partner_tier

    return partner_tier(partner)


def _paying_count(session: Session, partner_id: int) -> int:
    rows = session.scalars(
        select(PartnerAccrual.user_id).where(
            PartnerAccrual.partner_id == partner_id,
            PartnerAccrual.status != "cancelled",
        )
    ).all()
    return len(set(rows))


def _rank_view(session: Session, partner_id: int) -> dict:
    paying = _paying_count(session, partner_id)
    if paying >= 150:
        name, nxt, badge = "PRO", None, "персональные промо-посты и свой персонаж"
    elif paying >= 50:
        name, nxt, badge = "Gold", 150, "приоритетные выплаты за 24 ч"
    elif paying >= 10:
        name, nxt, badge = "Silver", 50, ""
    else:
        name, nxt, badge = "Bronze", 10, ""
    left = 0 if nxt is None else max(0, nxt - paying)
    floor = 0 if name == "Bronze" else 10 if name == "Silver" else 50 if name == "Gold" else 150
    span = 10 if name == "Bronze" else 40 if name == "Silver" else 100 if name == "Gold" else 1
    progress = 100 if nxt is None else min(100, int(100 * (paying - floor) / span))
    return {
        "name": name,
        "paying": paying,
        "next": nxt,
        "left": left,
        "badge": badge,
        "progress": progress,
    }


@db_event.listens_for(Session, "after_commit")
def _deliver_sales(session: Session) -> None:
    if session.in_nested_transaction():
        return
    for partner, amount in session.info.pop("partner_sales", []):
        notify_partner_event(session, partner, "sale", amount=amount)


@db_event.listens_for(Session, "after_transaction_end")
def _clear_sales(session: Session, transaction) -> None:
    if transaction.parent is None:
        session.info.pop("partner_sales", None)


def notify_partner_event(session: Session, partner: Partner, kind: str, *, extra: str = "", amount: str = "") -> None:
    """Best-effort Telegram note. A failed send must never roll back money or a redeem."""
    if partner is None or not partner.tg_chat_id:
        return
    if kind in {"sale", "promo"} and partner.notify_sales is False:
        return
    if kind == "sale":
        text = f"Покупка по вашей ссылке. Начислено {amount} ₽ на удержании."
    elif kind == "promo":
        text = f"Промокод {extra} активировали."
    elif kind == "payout":
        labels = {"approved": "одобрена", "paid": "выплачена", "rejected": "отклонена"}
        text = f"Заявка на выплату {amount} ₽ {labels.get(extra, extra)}."
    else:
        return
    settings = get_settings()
    token = (settings.partners_bot_token or settings.bot_token or "").strip()
    if not token:
        return
    try:
        httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": int(partner.tg_chat_id), "text": text[:500]},
            timeout=8,
        )
    except httpx.HTTPError:
        log.warning("Partner notification delivery failed")


def issue_notify_link(session: Session, user: User, now: datetime | None = None, *, verified_username: str = "") -> dict:
    partner = _active(session, user)
    moment = naive_utc(now)
    token = secrets.token_urlsafe(12)
    partner.notify_token = token
    partner.notify_expires = moment + timedelta(minutes=30)
    session.commit()
    settings = get_settings()
    username = (verified_username or settings.bot_username).lstrip("@")
    return {
        "url": f"https://t.me/{username}?start=pn_{token}",
        "expires_at": partner.notify_expires.isoformat(),
        "tg_linked": bool(partner.tg_chat_id),
        "notify_sales": bool(partner.notify_sales) if partner.notify_sales is not None else True,
    }


def bind_notify_chat(session: Session, token: str, chat_id: int, now: datetime | None = None) -> str:
    moment = naive_utc(now)
    clean = (token or "").strip()
    if not clean:
        return "Ссылка для уведомлений уже не действует. Запросите новую в кабинете."
    partner = session.scalar(select(Partner).where(Partner.notify_token == clean))
    if partner is None or not partner.notify_expires or partner.notify_expires < moment:
        return "Ссылка для уведомлений уже не действует. Запросите новую в кабинете."
    partner.tg_chat_id = int(chat_id)
    partner.notify_sales = True
    partner.notify_token = ""
    partner.notify_expires = None
    session.commit()
    return "Telegram привязан. Сюда будут приходить покупки, промокоды и статусы выплат."


def set_notify_sales(session: Session, user: User, enabled: bool) -> dict:
    partner = _active(session, user)
    partner.notify_sales = bool(enabled)
    session.commit()
    return {
        "notify_sales": bool(partner.notify_sales),
        "tg_linked": bool(partner.tg_chat_id),
    }


def analytics(session: Session, user: User, days: int = 30, now: datetime | None = None) -> dict:
    partner = _active(session, user)
    span = days if days in {7, 30, 90} else 30
    moment = naive_utc(now)
    end = moment.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    start = end - timedelta(days=span)
    links = session.scalars(select(PartnerLink).where(PartnerLink.partner_id == partner.id)).all()
    link_ids = [item.id for item in links]
    clicks = []
    if link_ids:
        clicks = session.scalars(
            select(PartnerClick).where(
                PartnerClick.link_id.in_(link_ids),
                PartnerClick.created_at >= start,
                PartnerClick.created_at < end,
            )
        ).all()
    signups = session.scalars(
        select(User).where(User.partner_id == partner.id, User.created_at >= start, User.created_at < end)
    ).all()
    accruals = session.scalars(
        select(PartnerAccrual).where(
            PartnerAccrual.partner_id == partner.id,
            PartnerAccrual.status != "cancelled",
            PartnerAccrual.created_at >= start,
            PartnerAccrual.created_at < end,
        )
    ).all()
    from app.models import PartnerPromoCode, PromoRedemption

    codes = session.scalars(select(PartnerPromoCode).where(PartnerPromoCode.partner_id == partner.id)).all()
    redemptions = session.scalars(
        select(PromoRedemption).where(
            PromoRedemption.partner_id == partner.id,
            PromoRedemption.created_at >= start,
            PromoRedemption.created_at < end,
        )
    ).all()
    attributed = {row.id: row.created_at for row in signups}
    for redemption in redemptions:
        if redemption.attributed:
            attributed.setdefault(redemption.user_id, redemption.created_at)
    series = []
    cursor = start
    while cursor < end:
        key = cursor.date().isoformat()
        nxt = cursor + timedelta(days=1)
        day_clicks = sum(1 for row in clicks if cursor <= row.created_at < nxt)
        day_starts = sum(1 for moment in attributed.values() if cursor <= moment < nxt)
        day_rev = sum((money(row.share) for row in accruals if cursor <= row.created_at < nxt), Decimal("0"))
        series.append({"day": key, "clicks": day_clicks, "starts": day_starts, "revenue": _q(day_rev)})
        cursor = nxt
    click_n = len(clicks) + len(redemptions)
    start_n = len(attributed)
    pay_n = len(accruals)
    earned = sum((money(row.share) for row in accruals), Decimal("0"))
    epc = money(earned / click_n) if click_n else Decimal("0")
    comparison = []
    for link in links:
        stats = _link_stats(session, link, moment)
        comparison.append({
            "kind": "link",
            "id": link.id,
            "title": link.title,
            "code": link.code,
            "clicks": stats["clicks"],
            "starts": stats["signups"],
            "payments": stats["purchases"],
            "conversion": round(100 * stats["purchases"] / stats["clicks"], 1) if stats["clicks"] else 0,
            "revenue": stats["earned"],
        })
    from app.promo import _code_stats

    for code in codes:
        stats = _code_stats(session, code)
        activations = stats["activations"]
        comparison.append({
            "kind": "promo",
            "id": code.id,
            "title": code.code,
            "code": code.code,
            "clicks": activations,
            "starts": activations,
            "payments": stats["paying_users"],
            "conversion": round(100 * stats["paying_users"] / activations, 1) if activations else 0,
            "revenue": stats["revenue"],
        })
    return {
        "days": span,
        "period": {"start": start.date().isoformat(), "end": (end - timedelta(days=1)).date().isoformat()},
        "series": series,
        "funnel": {
            "clicks": click_n,
            "starts": start_n,
            "payments": pay_n,
            "click_to_start": round(100 * start_n / click_n, 1) if click_n else 0,
            "start_to_pay": round(100 * pay_n / start_n, 1) if start_n else 0,
            "click_to_pay": round(100 * pay_n / click_n, 1) if click_n else 0,
        },
        "epc": _q(epc),
        "earned": _q(earned),
        "comparison": comparison,
        "rank": _rank_view(session, partner.id),
    }


def payout_history(session: Session, user: User) -> list[dict]:
    partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
    if partner is None:
        return []
    rows = session.scalars(
        select(PartnerPayout).where(PartnerPayout.partner_id == partner.id).order_by(PartnerPayout.id.desc())
    ).all()
    return [
        {
            "id": row.id,
            "amount": row.amount,
            "method": row.method,
            "mask": mask_requisites(row.method, row.requisites),
            "status": row.status,
            "created_at": row.created_at.date().isoformat() if row.created_at else "",
            "paid_at": row.paid_at.date().isoformat() if row.paid_at else "",
        }
        for row in rows
    ]
