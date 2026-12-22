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
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.locking import locked_row
from app.models import AuditEntry

from app.clock import naive_utc
from app.config import Settings, get_settings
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
        fee = _rollypay_fee(event, gross, settings)
    if fee > gross:
        fee = gross
    net = money(gross - fee)
    share = money(net * share_rate)
    return gross, fee, net, share


def _rollypay_fee(event: dict | None, gross: Decimal, settings: Settings) -> Decimal:
    for key in ("fee", "commission", "fee_amount"):
        if event and event.get(key) not in (None, ""):
            try:
                return money(event[key])
            except ValueError:
                continue
    return money(gross * _dec(settings, "partner_rollypay_fee_rate"))


def _link(session: Session, code: str) -> PartnerLink | None:
    if not code:
        return None
    return session.scalar(select(PartnerLink).where(PartnerLink.code == code))


def note_partner_start(session: Session, user: User, created: bool, start_param: str, ip: str = "") -> None:
    """Count a unique click. Attribute only a brand-new user who is not already a friend's referral."""
    code = parse_partner_code(start_param)
    if not code or user is None:
        return
    link = _link(session, code)
    if link is None:
        return
    partner = session.get(Partner, link.partner_id)
    if partner is None or partner.status != "active":
        return
    owner = session.get(User, partner.user_id)
    if owner is not None and int(owner.telegram_id or 0) == int(user.telegram_id or 0):
        return
    _click(session, link, int(user.telegram_id or 0), ip)
    if not created or user.referred_by_id or user.partner_id:
        return
    user.partner_id = partner.id
    user.partner_link_id = link.id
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
        select(func.count()).select_from(User).where(User.partner_id == partner.id, User.created_at >= since)
    ) or 0
    if int(signups) >= FRAUD_SIGNUPS_PER_DAY:
        _freeze(partner, "Слишком много регистраций за сутки")


def _freeze(partner: Partner, note: str) -> None:
    partner.payouts_frozen = True
    if note and note not in (partner.fraud_note or ""):
        partner.fraud_note = note[:255]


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
    if not buyer.partner_id:
        return "skip"
    partner = session.get(Partner, buyer.partner_id)
    if partner is None or partner.status != "active":
        return "skip"
    if partner.user_id == buyer.id:
        return "skip"
    if _same_requisites(partner, event):
        _freeze(partner, "Покупка с реквизитов партнёра")
        return "skip"
    existing = session.scalar(select(PartnerAccrual.id).where(PartnerAccrual.order_id == payment.order_id))
    if existing:
        return "duplicate"
    settings = get_settings()
    gross, fee, net, share = economics(payment, event, settings)
    if share <= 0:
        return "skip"
    moment = naive_utc(now)
    hold_days = int(settings.partner_hold_days)
    row = PartnerAccrual(
        order_id=payment.order_id,
        partner_id=partner.id,
        link_id=buyer.partner_link_id,
        user_id=buyer.id,
        gross=_q(gross),
        fee=_q(fee),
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
    return "ok"


def _same_requisites(partner: Partner, event: dict | None) -> bool:
    stored = re.sub(r"\D", "", partner.payout_requisites or "")
    if len(stored) < 4 or not event:
        return False
    blob = " ".join(str(event.get(key) or "") for key in ("card", "pan", "phone", "account", "requisites"))
    digits = re.sub(r"\D", "", blob)
    return bool(digits) and stored[-4:] == digits[-4:] and stored in digits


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
    rows = session.scalars(select(PartnerAccrual).where(PartnerAccrual.partner_id == partner_id)).all()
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
    payouts = session.scalars(select(PartnerPayout).where(PartnerPayout.partner_id == partner_id)).all()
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


def apply_for_program(session: Session, user: User, channel: str, audience: int = 0) -> Partner:
    title = " ".join((channel or "").split())[:128]
    if len(title) < 2:
        _fail(400, "Напиши, как называется канал")
    existing = session.scalar(select(Partner).where(Partner.user_id == user.id))
    if existing is not None:
        if existing.status == "rejected":
            existing.status = "pending"
            existing.channel = title
            existing.audience = max(0, int(audience or 0))
            existing.reviewed_at = None
            session.commit()
            notify_owner(f"Заявка в партнёрку снова: {title}. Открой панель → Партнёры.")
            return existing
        return existing
    row = Partner(
        user_id=user.id,
        status="pending",
        channel=title,
        audience=max(0, int(audience or 0)),
    )
    session.add(row)
    session.commit()
    notify_owner(f"Новая заявка в партнёрку: {title}, @{user.username or user.telegram_id}. Открой панель → Партнёры.")
    return row


def review_partner(session: Session, partner_id: int, *, approve: bool, actor: int,
                   now: datetime | None = None) -> Partner:
    partner = locked_row(session, Partner, Partner.id == partner_id)
    if partner is None:
        _fail(404, "Заявка не найдена")
    decision = "active" if approve else "rejected"
    if partner.status == decision:
        return partner
    if partner.status != "pending":
        _fail(409, "Заявка уже рассмотрена. Обнови список.")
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


def save_requisites(session: Session, user: User, method: str, requisites: str) -> Partner:
    partner = _active(session, user)
    if method not in {"rub", "ton"}:
        _fail(400, "Способ выплаты: карта или СБП, либо USDT в сети TON")
    clean = " ".join((requisites or "").split())[:255]
    if len(clean) < 4:
        _fail(400, "Укажи реквизиты для выплаты")
    open_request = session.scalar(
        select(PartnerPayout.id).where(
            PartnerPayout.partner_id == partner.id,
            PartnerPayout.status.in_(("requested", "approved")),
        )
    )
    if open_request:
        _fail(400, "Реквизиты можно сменить, когда нет заявки в работе")
    partner.payout_method = method
    partner.payout_requisites = clean
    session.commit()
    return partner


def request_payout(session: Session, user: User, amount: str = "", now: datetime | None = None) -> PartnerPayout:
    partner = locked_row(session, Partner, Partner.user_id == user.id)
    if partner is None or partner.status != "active":
        _fail(403, "Кабинет откроется после одобрения заявки")
    if partner.payouts_frozen:
        _fail(403, "Выплаты на паузе: мы проверяем переходы. Напишите в поддержку.")
    if not partner.payout_requisites or partner.payout_method not in {"rub", "ton"}:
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
    notify_owner(
        f"Запрос выплаты: {partner.channel}, {_q(wanted)} ₽, { 'TON' if partner.payout_method == 'ton' else 'карта или СБП' }."
    )
    return row


def set_payout_status(session: Session, payout_id: int, status: str, now: datetime | None = None, *, actor: int) -> PartnerPayout:
    if status not in {"approved", "rejected", "paid"}:
        _fail(400, "Неизвестный статус")
    row = locked_row(session, PartnerPayout, PartnerPayout.id == payout_id)
    if row is None:
        _fail(404, "Заявка не найдена")
    if row.status in {"paid", "rejected"}:
        _fail(400, "Эта заявка уже закрыта")
    if row.status == status:
        return row
    if status != "rejected":
        partner = locked_row(session, Partner, Partner.id == row.partner_id)
        if not partner or partner.payouts_frozen or money(balances(session, row.partner_id, naive_utc(now))["debt"]) > 0:
            _fail(409, "Проверь баланс и статус партнёра перед выплатой")
    session.add(AuditEntry(actor=actor, action="payout." + status, target=row.id,
                           detail=f"{row.status} {row.amount}"))
    row.status = status
    if status == "paid":
        row.paid_at = naive_utc(now)
    session.commit()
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


def notify_owner(text: str) -> None:
    settings = get_settings()
    token = (settings.admin_bot_token or "").strip()
    chat = int(settings.owner_telegram_id or settings.admin_telegram_id or 0)
    if not token or not chat:
        return
    try:
        httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": text[:500]},
            timeout=8,
        )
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
    moment = naive_utc(now)
    partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
    settings = get_settings()
    offer = public_offer()
    if partner is None:
        return {"status": "", "offer": offer}
    box = balances(session, partner.id, moment)
    links = session.scalars(select(PartnerLink).where(PartnerLink.partner_id == partner.id).order_by(PartnerLink.id)).all()
    return {
        "status": partner.status,
        "channel": partner.channel,
        "audience": partner.audience or 0,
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
    moment = naive_utc(now)
    partners = session.scalars(select(Partner).order_by(Partner.id.desc())).all()
    rows = []
    revenue = Decimal("0")
    owed = Decimal("0")
    held = Decimal("0")
    for partner in partners:
        user = session.get(User, partner.user_id)
        box = balances(session, partner.id, moment)
        signups = session.scalar(select(func.count()).select_from(User).where(User.partner_id == partner.id)) or 0
        purchases = session.scalar(
            select(func.count()).select_from(PartnerAccrual).where(
                PartnerAccrual.partner_id == partner.id,
                PartnerAccrual.status != "cancelled",
            )
        ) or 0
        gross = session.scalars(
            select(PartnerAccrual).where(PartnerAccrual.partner_id == partner.id, PartnerAccrual.status != "cancelled")
        ).all()
        gross_sum = sum((money(item.gross) for item in gross), Decimal("0"))
        revenue += gross_sum
        owed += money(box["available"]) + money(box["reserved"])
        held += money(box["held"])
        rows.append({
            "id": partner.id,
            "channel": partner.channel,
            "username": (user.username if user else "") or "",
            "audience": partner.audience or 0,
            "status": partner.status,
            "frozen": bool(partner.payouts_frozen),
            "fraud_note": partner.fraud_note or "",
            "signups": int(signups),
            "purchases": int(purchases),
            "revenue": _q(gross_sum),
            "owed": box["available"],
            "held": box["held"],
            "method": partner.payout_method or "",
            "mask": mask_requisites(partner.payout_method, partner.payout_requisites),
        })
    payouts = session.scalars(select(PartnerPayout).order_by(PartnerPayout.id.desc()).limit(40)).all()
    payout_rows = []
    for item in payouts:
        partner = session.get(Partner, item.partner_id)
        payout_rows.append({
            "id": item.id,
            "channel": partner.channel if partner else "",
            "amount": item.amount,
            "method": item.method,
            "mask": mask_requisites(item.method, item.requisites),
            "status": item.status,
            "created_at": item.created_at.isoformat() if item.created_at else "",
            "paid_at": item.paid_at.date().isoformat() if item.paid_at else "",
        })
    pending = sum(1 for row in rows if row["status"] == "pending")
    active = sum(1 for row in rows if row["status"] == "active")
    open_payouts = sum(1 for item in payouts if item.status == "requested")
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
