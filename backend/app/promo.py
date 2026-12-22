"""Partner promo codes: self-chosen names, audience-scaled rewards, one redeem per user."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.locking import locked_row
from app.models import (
    OwnedItem,
    Partner,
    PartnerAccrual,
    PartnerLink,
    PartnerPromoCode,
    PromoAttempt,
    PromoRedemption,
    User,
)
from app.wardrobe import CATALOG, SETS, grant_item

MAX_ACTIVE_CODES = 5
ATTEMPTS_PER_HOUR = 5
_CODE = re.compile(r"^[A-Z0-9_-]{4,16}$")
TIERS = ("micro", "medium", "large", "top")
RESERVED = {
    "ADMIN", "YAPPO", "FREE", "TEST", "SUPPORT", "OWNER", "SYSTEM", "NULL",
    "PROMO", "CODE", "PARTNER", "STAFF", "MODER", "HELP", "BOT", "TELEGRAM",
}
PROFANITY = {
    "FUCK", "SHIT", "BITCH", "CUNT", "DICK", "SLUT", "WHORE", "FAG", "NIGGER",
    "NIGGA", "FAGGOT", "RETARD", "SUKA", "BLYAT", "BLYAD", "HUI", "HUY", "XYI",
    "PIZDA", "PIDOR", "PIDAR", "EBAL", "EBLAN", "MUDAK", "GAN DON", "GANDON",
    "ZALUPA", "DROCH", "SUCHARA", "MRAZ",
}

TIER_REWARDS = {
    "micro": {"coins": 100, "wardrobe": [], "sets": [], "premium_days": 0, "mascot": ""},
    "medium": {"coins": 200, "wardrobe": ["micpin"], "sets": [], "premium_days": 0, "mascot": ""},
    "large": {
        "coins": 350,
        "wardrobe": ["studiocap", "goldmic", "nightjacket"],
        "sets": ["studio"],
        "premium_days": 3,
        "mascot": "",
    },
    "top": {"coins": 500, "wardrobe": [], "sets": [], "premium_days": 0, "mascot": "lumi"},
}


def _fail(status: int, detail: str):
    from app.services import ServiceError

    raise ServiceError(status, detail)


def normalize_code(raw: str) -> str:
    return (raw or "").strip().upper()


def tier_from_audience(audience: int) -> str:
    size = max(0, int(audience or 0))
    if size >= 200_000:
        return "top"
    if size >= 50_000:
        return "large"
    if size >= 10_000:
        return "medium"
    return "micro"


def partner_tier(partner: Partner) -> str:
    chosen = (partner.audience_tier or "").strip().lower()
    if chosen in TIERS:
        return chosen
    return tier_from_audience(partner.audience or 0)


def default_reward(tier: str) -> dict:
    spec = TIER_REWARDS.get(tier) or TIER_REWARDS["micro"]
    return {
        "coins": int(spec["coins"]),
        "wardrobe": list(spec["wardrobe"]),
        "sets": list(spec["sets"]),
        "premium_days": int(spec["premium_days"]),
        "mascot": spec["mascot"],
    }


def parse_reward(raw: str | dict | None) -> dict:
    data = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw or "{}")
        except json.JSONDecodeError:
            data = {}
    if not isinstance(data, dict):
        data = {}
    wardrobe = data.get("wardrobe") or data.get("wardrobe_item_id") or []
    if isinstance(wardrobe, str):
        wardrobe = [wardrobe] if wardrobe else []
    sets = data.get("sets") or []
    if isinstance(sets, str):
        sets = [sets] if sets else []
    mascot = str(data.get("mascot") or data.get("secret_character_id") or "")
    try:
        coins = max(0, int(data.get("coins") or 0))
    except (TypeError, ValueError):
        coins = 0
    try:
        premium_days = max(0, int(data.get("premium_days") or 0))
    except (TypeError, ValueError):
        premium_days = 0
    clean_items = [str(item) for item in wardrobe if str(item)]
    clean_sets = [str(item) for item in sets if str(item)]
    return {
        "coins": coins,
        "wardrobe": clean_items,
        "sets": clean_sets,
        "premium_days": premium_days,
        "mascot": mascot,
    }


def dump_reward(reward: dict) -> str:
    return json.dumps(parse_reward(reward), ensure_ascii=False)


def _blocked(code: str) -> bool:
    compact = code.replace("-", "").replace("_", "")
    if code in RESERVED or compact in RESERVED:
        return True
    for word in PROFANITY:
        token = word.replace(" ", "")
        if token and (token in compact or token in code):
            return True
    return False


def validate_new_code(session: Session, raw: str) -> str:
    code = normalize_code(raw)
    if not _CODE.match(code):
        _fail(400, "Код: 4–16 символов, латиница, цифры, _ или -")
    if _blocked(code):
        _fail(400, "Этот код нельзя использовать. Придумайте другой")
    taken = session.scalar(select(PartnerPromoCode.id).where(PartnerPromoCode.code == code))
    if taken:
        _fail(409, "Такой код уже занят")
    link = session.scalar(select(PartnerLink.id).where(func.upper(PartnerLink.code) == code))
    if link:
        _fail(409, "Такой код уже занят")
    return code


def _active_partner(session: Session, user: User) -> Partner:
    partner = session.scalar(select(Partner).where(Partner.user_id == user.id))
    if partner is None or partner.status != "active":
        _fail(403, "Кабинет откроется после одобрения заявки")
    return partner


def _code_stats(session: Session, row: PartnerPromoCode) -> dict:
    redemptions = session.scalars(select(PromoRedemption).where(PromoRedemption.code_id == row.id)).all()
    user_ids = [item.user_id for item in redemptions]
    paying = 0
    revenue = 0
    if user_ids:
        accruals = session.scalars(
            select(PartnerAccrual).where(
                PartnerAccrual.partner_id == row.partner_id,
                PartnerAccrual.user_id.in_(user_ids),
                PartnerAccrual.status != "cancelled",
            )
        ).all()
        paying = len({item.user_id for item in accruals})
        from app.payments import money

        revenue = sum((money(item.share) for item in accruals), money(0))
        revenue = str(revenue)
    else:
        revenue = "0.00"
    reward = parse_reward(row.reward_json)
    return {
        "id": row.id,
        "code": row.code,
        "tier": row.tier,
        "reward": reward,
        "max_uses": row.max_uses,
        "uses": int(row.uses or 0),
        "activations": len(redemptions),
        "paying_users": paying,
        "revenue": revenue if isinstance(revenue, str) else "0.00",
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "active": bool(row.active),
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


def list_partner_codes(session: Session, user: User) -> dict:
    partner = _active_partner(session, user)
    rows = session.scalars(
        select(PartnerPromoCode).where(PartnerPromoCode.partner_id == partner.id).order_by(PartnerPromoCode.id.desc())
    ).all()
    active = sum(1 for row in rows if row.active)
    return {
        "tier": partner_tier(partner),
        "limit": MAX_ACTIVE_CODES,
        "active": active,
        "items": [_code_stats(session, row) for row in rows],
    }


def create_partner_code(session: Session, user: User, raw: str) -> dict:
    partner = _active_partner(session, user)
    active = session.scalar(
        select(func.count()).select_from(PartnerPromoCode).where(
            PartnerPromoCode.partner_id == partner.id,
            PartnerPromoCode.active.is_(True),
        )
    ) or 0
    if int(active) >= MAX_ACTIVE_CODES:
        _fail(400, "Можно держать до 5 активных кодов. Сначала отключите один")
    code = validate_new_code(session, raw)
    tier = partner_tier(partner)
    row = PartnerPromoCode(
        code=code,
        partner_id=partner.id,
        tier=tier,
        reward_json=dump_reward(default_reward(tier)),
        uses=0,
        active=True,
    )
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        _fail(409, "Такой код уже занят")
    session.refresh(row)
    return _code_stats(session, row)


def set_partner_code_active(session: Session, user: User, code_id: int, active: bool) -> dict:
    partner = _active_partner(session, user)
    row = session.get(PartnerPromoCode, code_id)
    if row is None or row.partner_id != partner.id:
        _fail(404, "Код не найден")
    if active and not row.active:
        current = session.scalar(
            select(func.count()).select_from(PartnerPromoCode).where(
                PartnerPromoCode.partner_id == partner.id,
                PartnerPromoCode.active.is_(True),
            )
        ) or 0
        if int(current) >= MAX_ACTIVE_CODES:
            _fail(400, "Можно держать до 5 активных кодов. Сначала отключите один")
    row.active = bool(active)
    session.commit()
    return _code_stats(session, row)


def _note_attempt(session: Session, user_id: int, now: datetime) -> None:
    session.add(PromoAttempt(user_id=user_id, created_at=now))
    session.flush()
    since = now - timedelta(hours=1)
    count = session.scalar(
        select(func.count()).select_from(PromoAttempt).where(
            PromoAttempt.user_id == user_id,
            PromoAttempt.created_at >= since,
        )
    ) or 0
    if int(count) > ATTEMPTS_PER_HOUR:
        session.commit()
        _fail(429, "Слишком много попыток. Подождите час и попробуйте снова")


def _self_partner(session: Session, partner: Partner, user: User) -> bool:
    if partner.user_id == user.id:
        return True
    if partner.verified_telegram_id and int(partner.verified_telegram_id) == int(user.telegram_id or 0):
        return True
    owner = session.get(User, partner.user_id)
    if owner is not None and int(owner.telegram_id or 0) == int(user.telegram_id or 0) and int(user.telegram_id or 0) > 0:
        return True
    if partner.email and user.email and partner.email.lower() == user.email.lower():
        return True
    return False


def _grant_rewards(session: Session, user: User, reward: dict, now: datetime) -> dict:
    from app.gamification import extend_premium
    from app.content import MASCOTS

    granted = {"coins": 0, "wardrobe": [], "premium_days": 0, "mascot": "", "premium_until": None}
    coins = int(reward.get("coins") or 0)
    if coins:
        user.coins = (user.coins or 0) + coins
        granted["coins"] = coins
    items = list(reward.get("wardrobe") or [])
    for set_id in reward.get("sets") or []:
        spec = next((row for row in SETS if row["id"] == set_id), None)
        if spec:
            items.extend(spec["items"])
    seen = []
    names = {row["id"]: row["name"] for row in CATALOG}
    for item_id in items:
        if item_id in seen:
            continue
        seen.append(item_id)
        grant_item(session, user, item_id)
        granted["wardrobe"].append({"id": item_id, "name": names.get(item_id, item_id)})
    days = int(reward.get("premium_days") or 0)
    if days:
        user.premium_until = extend_premium(user.premium_until, days, now)
        granted["premium_days"] = days
        granted["premium_until"] = user.premium_until.isoformat() if user.premium_until else None
    mascot = str(reward.get("mascot") or "")
    if mascot and mascot in MASCOTS:
        token = f"mascot:{mascot}"[:32]
        owned = session.scalar(select(OwnedItem.id).where(OwnedItem.user_id == user.id, OwnedItem.item_id == token))
        if owned is None:
            session.add(OwnedItem(user_id=user.id, item_id=token))
            session.flush()
        granted["mascot"] = mascot
        granted["mascot_name"] = MASCOTS[mascot]["name"]
    return granted


def reward_lines(granted: dict) -> list[str]:
    lines = []
    if granted.get("coins"):
        lines.append(f"+{granted['coins']} монет")
    for item in granted.get("wardrobe") or []:
        lines.append(f"вещь «{item['name']}»")
    if granted.get("premium_days"):
        lines.append(f"Premium на {granted['premium_days']} дн.")
    if granted.get("mascot"):
        lines.append(f"спутник {granted.get('mascot_name') or granted['mascot']}")
    return lines


def redeem_promo(session: Session, user: User, raw: str, now: datetime | None = None) -> dict:
    moment = naive_utc(now)
    locked_row(session, User, User.id == user.id)
    _note_attempt(session, user.id, moment)
    code = normalize_code(raw)
    if not code:
        session.commit()
        _fail(400, "Введите промокод")
    if not _CODE.match(code):
        session.commit()
        _fail(400, "Проверьте промокод: 4–16 символов, латиница, цифры, _ или -")
    row = session.scalar(select(PartnerPromoCode).where(PartnerPromoCode.code == code))
    if row is None or not row.active:
        session.commit()
        _fail(404, "Такого промокода нет или он уже выключен")
    if row.expires_at and row.expires_at <= moment:
        session.commit()
        _fail(400, "Срок этого промокода уже вышел")
    partner = session.get(Partner, row.partner_id)
    if partner is None or partner.status != "active":
        session.commit()
        _fail(400, "Этот промокод сейчас не действует")
    if _self_partner(session, partner, user):
        session.commit()
        _fail(400, "Свой промокод активировать нельзя")
    already = session.scalar(select(PromoRedemption.id).where(PromoRedemption.user_id == user.id))
    if already:
        session.commit()
        _fail(409, "Промокод партнёра можно активировать только один раз")
    if row.max_uses is not None and int(row.uses or 0) >= int(row.max_uses):
        session.commit()
        _fail(400, "Этот промокод уже разобрали")

    dialect = session.get_bind().dialect.name
    active_sql = "active IS TRUE" if dialect == "postgresql" else "active = 1"
    result = session.execute(
        text(
            "UPDATE partner_promo_codes SET uses = uses + 1 "
            f"WHERE id = :id AND {active_sql} "
            "AND (max_uses IS NULL OR uses < max_uses) "
            "AND (expires_at IS NULL OR expires_at > :now)"
        ),
        {"id": row.id, "now": moment},
    )
    if result.rowcount != 1:
        session.commit()
        _fail(400, "Этот промокод уже разобрали")

    attributed = False
    if not user.partner_id:
        user.partner_id = partner.id
        attributed = True
    reward = parse_reward(row.reward_json)
    granted = _grant_rewards(session, user, reward, moment)
    snapshot = {**reward, "granted": granted}
    session.add(PromoRedemption(
        user_id=user.id,
        code_id=row.id,
        partner_id=partner.id,
        attributed=attributed,
        reward_snapshot_json=json.dumps(snapshot, ensure_ascii=False),
        created_at=moment,
    ))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        _fail(409, "Промокод партнёра можно активировать только один раз")
    from app.partners import notify_partner_event

    notify_partner_event(session, partner, "promo", extra=code)
    lines = reward_lines(granted)
    return {
        "ok": True,
        "code": code,
        "attributed": attributed,
        "reward": granted,
        "message": "Промокод принят. " + (", ".join(lines) if lines else "Награды уже были у вас."),
        "lines": lines,
        "coins": user.coins or 0,
        "premium_until": user.premium_until.isoformat() if user.premium_until else None,
    }


def mascot_unlocked(session: Session, user: User, mascot_id: str) -> bool:
    from app.content import MASCOTS

    spec = MASCOTS.get(mascot_id) or {}
    if not spec.get("secret"):
        return True
    token = f"mascot:{mascot_id}"[:32]
    found = session.scalar(select(OwnedItem.id).where(OwnedItem.user_id == user.id, OwnedItem.item_id == token))
    return found is not None


def unlocked_mascots(session: Session, user: User) -> list[str]:
    from app.content import MASCOTS

    found = []
    for mascot_id, spec in MASCOTS.items():
        if spec.get("secret") and mascot_unlocked(session, user, mascot_id):
            found.append(mascot_id)
    return found


def admin_list_codes(session: Session) -> list[dict]:
    rows = session.scalars(select(PartnerPromoCode).order_by(PartnerPromoCode.id.desc())).all()
    items = []
    for row in rows:
        partner = session.get(Partner, row.partner_id)
        payload = _code_stats(session, row)
        payload["partner_id"] = row.partner_id
        payload["channel"] = partner.channel if partner else ""
        items.append(payload)
    return items


def admin_patch_code(session: Session, code_id: int, data: dict) -> dict:
    row = session.get(PartnerPromoCode, code_id)
    if row is None:
        _fail(404, "Код не найден")
    reward = parse_reward(row.reward_json)
    if "coins" in data and data["coins"] is not None:
        try:
            reward["coins"] = max(0, int(data["coins"]))
        except (TypeError, ValueError):
            _fail(400, "Монеты должны быть числом")
    if "wardrobe_item_id" in data:
        item_id = str(data.get("wardrobe_item_id") or "").strip()
        if item_id and not any(entry["id"] == item_id for entry in CATALOG):
            _fail(400, "Такой вещи нет в гардеробе")
        reward["wardrobe"] = [item_id] if item_id else []
    if "wardrobe" in data and data["wardrobe"] is not None:
        items = data["wardrobe"] if isinstance(data["wardrobe"], list) else [data["wardrobe"]]
        clean = []
        for item_id in items:
            token = str(item_id or "").strip()
            if not token:
                continue
            if not any(entry["id"] == token for entry in CATALOG):
                _fail(400, "Такой вещи нет в гардеробе")
            clean.append(token)
        reward["wardrobe"] = clean
    if "secret_character_id" in data or "mascot" in data:
        mascot = str(data.get("secret_character_id") or data.get("mascot") or "").strip()
        if mascot:
            from app.content import MASCOTS

            if mascot not in MASCOTS:
                _fail(400, "Такого спутника нет")
        reward["mascot"] = mascot
    if "premium_days" in data and data["premium_days"] is not None:
        try:
            reward["premium_days"] = max(0, int(data["premium_days"]))
        except (TypeError, ValueError):
            _fail(400, "Дни Premium должны быть числом")
    if "reward" in data and isinstance(data["reward"], dict):
        reward = parse_reward({**reward, **data["reward"]})
    row.reward_json = dump_reward(reward)
    if "max_uses" in data:
        if data["max_uses"] in (None, "", 0, "0"):
            row.max_uses = None
        else:
            try:
                row.max_uses = max(1, int(data["max_uses"]))
            except (TypeError, ValueError):
                _fail(400, "Лимит активаций должен быть числом")
    if "expires_at" in data:
        raw = data.get("expires_at")
        if not raw:
            row.expires_at = None
        else:
            try:
                row.expires_at = datetime.fromisoformat(str(raw).replace("Z", ""))
            except ValueError:
                _fail(400, "Дата окончания в формате ГГГГ-ММ-ДД")
    if "active" in data and data["active"] is not None:
        row.active = bool(data["active"])
    if "tier" in data and data["tier"]:
        tier = str(data["tier"]).strip().lower()
        if tier not in TIERS:
            _fail(400, "Уровень: micro, medium, large или top")
        row.tier = tier
    session.commit()
    return _code_stats(session, row)


def admin_set_tier(session: Session, partner_id: int, tier: str) -> dict:
    partner = session.get(Partner, partner_id)
    if partner is None:
        _fail(404, "Партнёр не найден")
    value = (tier or "").strip().lower()
    if value not in TIERS:
        _fail(400, "Уровень: micro, medium, large или top")
    partner.audience_tier = value
    session.commit()
    return {"id": partner.id, "audience_tier": partner.audience_tier, "tier": partner_tier(partner)}
