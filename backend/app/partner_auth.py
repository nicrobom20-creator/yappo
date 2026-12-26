"""Partner accounts: email registration, legacy phone login, bcrypt and cookie sessions.

Passwords are at least 12 characters and must not sit in the bundled top-10k list.
Have I Been Pwned is checked by k-anonymity when the network answers; if it does
not, the local list still applies and registration continues.
"""

import hashlib
import logging
import math
import re
import secrets
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt
import httpx
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.config import get_settings
from app.locking import locked_row
from app.models import Partner, PartnerSession, User
from app.partner_mail import send_email, smtp_configured
from app.ratelimit import LOGIN_FAILS_BEFORE_LOCK

log = logging.getLogger("yappo.partners.auth")

MIN_PASSWORD = 12
LOCK_MINUTES = 15
CODE_MINUTES = 15
RESEND_SECONDS = 60
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_COMMON: set[str] | None = None


def _passwords() -> set[str]:
    global _COMMON
    if _COMMON is None:
        path = Path(__file__).resolve().parent / "data" / "common-passwords.txt"
        words = set()
        if path.is_file():
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                word = line.strip().lower()
                if word:
                    words.add(word)
        _COMMON = words
    return _COMMON


def password_strength(password: str) -> int:
    """0–4 for the meter. The server still decides what is acceptable."""
    score = 0
    if len(password) >= 12:
        score += 1
    if len(password) >= 16:
        score += 1
    if re.search(r"[a-z]", password) and re.search(r"[A-Z]", password):
        score += 1
    kinds = sum(bool(re.search(pattern, password)) for pattern in (r"\d", r"[^A-Za-z0-9]"))
    return min(4, score + kinds)


def hibp_pwned(password: str) -> bool | None:
    """True if the password is in HIBP, False if not, None if the service did not answer."""
    import os

    if os.environ.get("YAPPO_TESTING"):
        return None
    digest = hashlib.sha1(password.encode()).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    try:
        response = httpx.get(
            f"https://api.pwnedpasswords.com/range/{prefix}",
            headers={"Add-Padding": "true", "User-Agent": "Yappo-partners"},
            timeout=3,
        )
    except httpx.HTTPError:
        log.warning("HIBP did not answer; the local password list still applies")
        return None
    if response.status_code != 200:
        log.warning("HIBP returned %s; the local password list still applies", response.status_code)
        return None
    for line in response.text.splitlines():
        part, _, _count = line.partition(":")
        if part.strip().upper() == suffix:
            return True
    return False


def password_error(password: str) -> str:
    if len((password or "").encode()) > 72:
        return "Пароль слишком длинный для текущего способа входа"
    if len(password or "") < MIN_PASSWORD or not password.strip():
        return "Пароль должен быть не короче 12 символов"
    if password.lower() in _passwords() or password.strip().lower() in _passwords():
        return "Этот пароль слишком известный. Придумайте другой"
    breached = hibp_pwned(password)
    if breached is True:
        return "Этот пароль уже светился в утечках. Придумайте другой"
    return ""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def password_matches(password: str, stored: str) -> bool:
    if not stored:
        return False
    try:
        return bcrypt.checkpw(password.encode(), stored.encode())
    except ValueError:
        return False


def normalize_email(value: str) -> str:
    email = (value or "").strip().lower()
    if (not _EMAIL.fullmatch(email) or len(email) > 255 or
            any(not char.isprintable() or char in ',;<>[]():"\\' for char in email)):
        _fail(400, "Проверьте адрес почты")
    return email


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    if len(digits) == 10:
        digits = "7" + digits
    if not 11 <= len(digits) <= 15:
        _fail(400, "Проверьте номер телефона")
    return "+" + digits


def luhn_ok(number: str) -> bool:
    digits = re.sub(r"\D", "", number or "")
    if not 16 <= len(digits) <= 19:
        return False
    total = 0
    alt = False
    for char in reversed(digits):
        digit = int(char)
        if alt:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
        alt = not alt
    return total % 10 == 0


def ton_ok(value: str) -> bool:
    text = (value or "").strip()
    if re.fullmatch(r"(EQ|UQ|kQ|0Q)[A-Za-z0-9_-]{46}", text):
        return True
    return bool(re.fullmatch(r"-?[0-9]:[0-9a-fA-F]{64}", text))


def _fail(status: int, detail: str | dict):
    from app.services import ServiceError

    raise ServiceError(status, detail)


def _code_hash(code: str) -> str:
    secret = get_settings().app_secret or "dev"
    return hashlib.sha256(f"{secret}:{code}".encode()).hexdigest()


def _new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def resend_after(partner: Partner) -> int:
    if partner.email_verified or not partner.code_expires or partner.contact_purpose != "verify":
        return 0
    sent = partner.code_expires - timedelta(minutes=CODE_MINUTES)
    return max(0, min(RESEND_SECONDS, math.ceil((sent - naive_utc()).total_seconds() + RESEND_SECONDS)))


def email_verification_required(partner: Partner) -> bool:
    # Pausing the policy also unblocks pending applications. Re-enabling it
    # never imposes a code on an account registered without one.
    return bool(get_settings().partner_require_verified_email and partner.require_verified_email
                and partner.status == "pending" and not partner.email_verified)


def verification_state(partner: Partner) -> dict:
    required = email_verification_required(partner)
    return {"email_verification_required": required, "resend_after": resend_after(partner) if required else 0}


def _shadow_user(session: Session, name: str) -> User:
    from app.ids import new_email_telegram_id, new_public_id
    from app.services import _code

    for _ in range(8):
        telegram_id = new_email_telegram_id()
        public_id = new_public_id()
        taken = session.scalar(select(User.id).where((User.telegram_id == telegram_id) | (User.public_id == public_id)))
        if taken is None:
            user = User(
                telegram_id=telegram_id,
                first_name=(name or "Партнёр")[:128],
                referral_code=_code(session),
                public_id=public_id,
                timezone="Europe/Moscow",
                daily_goal=15,
            )
            session.add(user)
            session.flush()
            return user
    _fail(500, "Не удалось создать кабинет")
    raise AssertionError


def _channel_url(raw: str) -> str:
    value = raw.strip()
    if not value:
        return ""
    handle = r"([a-z][a-z0-9_]{3,31})"
    pattern = "@" + handle if value.startswith("@") else r"(?:https://)?t\.me/" + handle + "/?"
    found = re.fullmatch(pattern, value, re.ASCII | re.IGNORECASE)
    if not found or len(raw) > 160:
        _fail(400, "Укажите публичный канал в формате @name или https://t.me/name")
    return "https://t.me/" + found[1]


def has_credentials(partner: Partner) -> bool:
    return bool(partner.password_hash and (partner.email or partner.phone))


def _reserve_email(session: Session, email: str, existing: Partner | None) -> None:
    # The legacy table permits multiple empty addresses. Serialize a normalized
    # non-empty address across both signup paths, even when it has no row yet.
    if session.get_bind().dialect.name == "postgresql":
        digest = hashlib.sha256(("partner-email:" + email).encode()).digest()
        session.execute(select(func.pg_advisory_xact_lock(int.from_bytes(digest[:8], "big", signed=True))))
    condition = func.lower(Partner.email) == email
    if existing is not None:
        condition = condition & (Partner.id != existing.id)
    if session.get_bind().dialect.name == "sqlite":
        conflict = locked_row(session, Partner, condition)
    else:
        conflict = session.scalar(select(Partner.id).where(condition).limit(1))
    if conflict is not None:
        _fail(409, "Эта почта уже используется в другом кабинете. Войдите по паролю")


def _arm_email_code(partner: Partner, purpose: str) -> str:
    code = _new_code()
    partner.code_hash = _code_hash(code)
    partner.code_expires = naive_utc() + timedelta(minutes=CODE_MINUTES)
    partner.code_tries = 0
    partner.contact_purpose = purpose
    partner.contact_token = ""
    partner.pending_chat = None
    return code


def _send_confirmation(session: Session, partner: Partner, code: str) -> dict:
    if send_email(partner.email, "Подтверждение почты Yappo", f"Код подтверждения: {code}\nОн действует 15 минут."):
        return {"need": "email", **verification_state(partner)}
    # Keep the application and retry timer. A failed delivery must not leave a usable code.
    row = locked_row(session, Partner, Partner.id == partner.id)
    if row and row.contact_purpose == "verify" and secrets.compare_digest(row.code_hash or "", _code_hash(code)):
        row.code_hash = ""
    session.commit()
    return {"need": "owner", "hint": "Заявка сохранена. Письмо не отправлено. Запросите код позже.",
            **verification_state(partner)}


def submit_application(session: Session, user: User | None, *, channel: str, audience: int = 0,
                       channel_url: str = "", promotion: str = "", email: str = "", password: str = "",
                       phone: str = "") -> tuple[Partner, dict]:
    """A signed-in application never looks up or switches the learner by email."""
    from app.partners import notify_application
    from app.services import is_real_telegram

    title = " ".join(channel.split())
    if not 2 <= len(title) <= 128 or "\x00" in title:
        _fail(400, "Название канала должно содержать от 2 до 128 символов")
    url = _channel_url(channel_url)
    if (len(promotion) > 300 or "\x00" in promotion
            or type(audience) is not int or not 0 <= audience <= 1_000_000_000):
        _fail(400, "Проверьте размер аудитории и описание продвижения")
    if phone:
        _fail(400, "Для новой заявки укажите почту вместо телефона")
    existing = None
    if user is not None:
        existing = session.scalar(select(Partner).where(Partner.user_id == user.id))
        if existing and existing.status != "rejected":
            return existing, {}
        if existing is None and not is_real_telegram(user):
            _fail(403, "Для новой заявки зарегистрируйте кабинет по почте или откройте бота в Telegram")

    # Run the password checks and hashing before obtaining database locks.
    code = None
    set_credentials = existing is None or not has_credentials(existing)
    if set_credentials:
        email = normalize_email(email)
        problem = password_error(password)
        if problem:
            _fail(400, problem)
        stored = hash_password(password)
    if user is not None:
        if locked_row(session, User, User.id == user.id) is None:
            _fail(401, "Войдите снова")
        existing = locked_row(session, Partner, Partner.user_id == user.id)
        if existing and existing.status != "rejected":
            return existing, {}
        if set_credentials != (existing is None or not has_credentials(existing)):
            _fail(409, "Кабинет изменился. Обновите страницу")
    if set_credentials:
        _reserve_email(session, email, existing)
    try:
        if user is None:
            user = _shadow_user(session, title)
        if existing is None:
            partner = Partner(user_id=user.id)
            session.add(partner)
        else:
            partner = existing
            partner.reviewed_at = None
            partner.submitted_at = naive_utc()
            partner.application_number = (partner.application_number or 1) + 1
        partner.status = "pending"
        partner.channel = title
        partner.channel_url = url
        partner.promotion = " ".join(promotion.split())
        partner.audience = audience
        if set_credentials:
            partner.email = email
            partner.password_hash = stored
            partner.email_verified = False
            partner.require_verified_email = get_settings().partner_require_verified_email
            if partner.require_verified_email:
                code = _arm_email_code(partner, "verify")
        elif not get_settings().partner_require_verified_email:
            partner.require_verified_email = False
        session.commit()
    except IntegrityError:
        session.rollback()
        _fail(409, "Кабинет уже существует. Обновите страницу")
    if not email_verification_required(partner):
        notify_application(partner, user, repeat=existing is not None)
        return partner, {"need": "review", **verification_state(partner)}
    if code is not None:
        return partner, _send_confirmation(session, partner, code)
    return partner, verification_state(partner)


def register_partner(session: Session, *, channel: str, password: str, email: str = "", phone: str = "",
                     audience: int = 0, channel_url: str = "", promotion: str = "") -> dict:
    partner, delivery = submit_application(
        session, None, channel=channel, password=password, email=email, phone=phone,
        audience=audience, channel_url=channel_url, promotion=promotion,
    )
    return {"partner_id": partner.id, "channel": partner.channel, **delivery}


def confirm_email(session: Session, partner: Partner, code: str) -> None:
    partner = locked_row(session, Partner, Partner.id == partner.id)
    if (not partner or not email_verification_required(partner) or not partner.email
            or partner.contact_purpose != "verify"):
        _fail(400, "Нет активного подтверждения почты")
    _check_code(session, partner, code)
    partner.email_verified = True
    partner.contact_purpose = ""
    session.commit()
    from app.partners import notify_application

    notify_application(partner, session.get(User, partner.user_id), repeat=(partner.application_number or 1) > 1)


def _check_code(session: Session, partner: Partner, code: str) -> None:
    if (partner.code_tries or 0) >= 5 or not partner.code_hash or not partner.code_expires or partner.code_expires <= naive_utc():
        _fail(400, "Код уже не действует. Запросите новый")
    partner.code_tries = int(partner.code_tries or 0) + 1
    if not secrets.compare_digest(partner.code_hash, _code_hash((code or "").strip())):
        session.commit()
        _fail(400, "Неверный код")
    partner.code_hash = ""
    partner.code_expires = None


def _login_target(session: Session, login: str) -> Partner | None:
    """Never select an arbitrary account if historical credentials conflict."""
    from app.services import ServiceError

    key = login.strip()
    if not key or "\x00" in key:
        return None
    if "@" in key:
        match = func.lower(Partner.email) == key.lower()
    else:
        try:
            phone = normalize_phone(key)
        except ServiceError:
            return None
        match = Partner.phone == phone
    candidates = session.scalars(select(Partner.id).where(match).limit(2)).all()
    if len(candidates) != 1:
        return None
    return locked_row(session, Partner, (Partner.id == candidates[0]) & match)


def login_partner(session: Session, login: str, password: str, now: datetime | None = None, *,
                  commit: bool = True) -> Partner:
    moment = naive_utc(now)
    partner = _login_target(session, login)
    if partner is not None and partner.locked_until and partner.locked_until > moment:
        _fail(429, "Вход временно закрыт после нескольких ошибок. Попробуйте позже")
    if partner is None or not password_matches(password, partner.password_hash or ""):
        if partner is not None:
            _register_failure(partner, moment)
            session.commit()
        _fail(401, "Неверная почта, телефон или пароль")
    partner.failed_logins = 0
    partner.locked_until = None
    if commit:
        session.commit()
    return partner


def _register_failure(partner: Partner, moment: datetime) -> None:
    partner.failed_logins = int(partner.failed_logins or 0) + 1
    if partner.failed_logins >= LOGIN_FAILS_BEFORE_LOCK:
        partner.locked_until = moment + timedelta(minutes=LOCK_MINUTES)


def open_session(session: Session, partner: Partner, now: datetime | None = None) -> tuple[str, str]:
    moment = naive_utc(now)
    raw = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    days = int(get_settings().partner_session_days or 14)
    session.add(PartnerSession(
        partner_id=partner.id,
        token_hash=hashlib.sha256(raw.encode()).hexdigest(),
        csrf=csrf,
        expires_at=moment + timedelta(days=days),
    ))
    session.commit()
    return raw, csrf


def partner_from_token(session: Session, raw: str, now: datetime | None = None) -> Partner | None:
    if not raw:
        return None
    row = session.scalar(select(PartnerSession).where(PartnerSession.token_hash == hashlib.sha256(raw.encode()).hexdigest()))
    if row is None or row.expires_at < naive_utc(now):
        return None
    return session.get(Partner, row.partner_id)


def session_csrf(session: Session, raw: str) -> str:
    row = session.scalar(select(PartnerSession).where(PartnerSession.token_hash == hashlib.sha256(raw.encode()).hexdigest()))
    return row.csrf if row else ""


def drop_session(session: Session, raw: str) -> None:
    row = session.scalar(select(PartnerSession).where(PartnerSession.token_hash == hashlib.sha256((raw or "").encode()).hexdigest()))
    if row is not None:
        session.delete(row)
        session.commit()


def resend_verification(session: Session, partner: Partner) -> dict:
    partner = locked_row(session, Partner, Partner.id == partner.id)
    if not partner:
        _fail(401, "Войдите снова")
    if email_verification_required(partner) and partner.email:
        wait = resend_after(partner)
        if wait:
            _fail(429, {"message": f"Новый код можно запросить через {wait} с", "resend_after": wait})
        code = _arm_email_code(partner, "verify")
        session.commit()
        return _send_confirmation(session, partner, code)
    if partner.phone and not partner.phone_verified:
        return {"need": "phone", "link": phone_link(session, partner, "verify")}
    return {}


def _can_reset_by_email(session: Session, partner: Partner) -> bool:
    # A sign-in identifier alone is not proof of control over a mailbox.
    # Preserve recovery for older standalone web accounts only.
    return bool(partner.email_verified or (not partner.application_number and session.scalar(select(User.id).where(
        User.id == partner.user_id, User.telegram_id < 0, User.email.is_(None)))))


def request_password_reset(session: Session, login: str) -> dict:
    partner = _login_target(session, login)
    if "@" in login:
        if partner and _can_reset_by_email(session, partner):
            code = _arm_email_code(partner, "reset-email")
            session.commit()
            send_email(partner.email, "Сброс пароля Yappo", f"Код: {code}\nОн действует 15 минут.")
        return {"need": "email"}
    if not partner:
        return {"need": "phone"}
    return {"need": "phone", "link": phone_link(session, partner, "reset")}


def reset_with_code(session: Session, login: str, code: str, password: str) -> None:
    problem = password_error(password)
    if problem:
        _fail(400, problem)
    partner = _login_target(session, login)
    if partner is None:
        _fail(400, "Код не подошёл")
    if "@" in login:
        # Old email-only challenges used the same purpose as phone resets.
        valid = (partner.contact_purpose == "reset-email"
                 or (partner.contact_purpose == "reset" and not partner.phone))
        valid = valid and _can_reset_by_email(session, partner)
    else:
        valid = partner.contact_purpose == "reset" and partner.phone_verified
    if not valid:
        _fail(400, "Код не подошёл")
    _check_code(session, partner, code)
    partner.password_hash = hash_password(password)
    session.query(PartnerSession).filter_by(partner_id=partner.id).delete()
    partner.contact_token = ""
    partner.pending_chat = None
    partner.contact_purpose = ""
    partner.failed_logins = 0
    partner.locked_until = None
    session.commit()


def phone_link(session: Session, partner: Partner, purpose: str) -> str:
    token = secrets.token_urlsafe(18)
    partner.contact_token = token
    partner.pending_chat = None
    partner.code_expires = naive_utc() + timedelta(minutes=CODE_MINUTES)
    partner.code_hash = ""
    partner.contact_purpose = purpose
    session.commit()
    username = get_settings().bot_username.lstrip("@")
    prefix = "pverify" if purpose == "verify" else "preset"
    return f"https://t.me/{username}?start={prefix}_{token}"


def begin_bot_contact(session: Session, token: str, chat_id: int, purpose: str) -> Partner | None:
    partner = session.scalar(select(Partner).where(Partner.contact_token == token, Partner.contact_purpose == purpose))
    if partner is None:
        return None
    if not token or not partner.code_expires or partner.code_expires <= naive_utc():
        return None
    partner.pending_chat = int(chat_id)
    session.commit()
    return partner


def confirm_contact(session: Session, chat_id: int, phone: str, telegram_id: int) -> str:
    partner = session.scalar(select(Partner).where(Partner.pending_chat == int(chat_id)))
    if partner is None or not partner.code_expires or partner.code_expires <= naive_utc():
        return ""
    try:
        number = normalize_phone(phone)
    except Exception:
        return "Этот номер не разобрать. Нажмите кнопку ещё раз."
    if number != partner.phone:
        return "Номер в Telegram не совпадает с тем, что указан в заявке."
    partner.verified_telegram_id = int(telegram_id)
    partner.phone_verified = True
    partner.pending_chat = None
    partner.contact_token = ""
    if partner.contact_purpose == "reset":
        code = _new_code()
        partner.code_hash = _code_hash(code)
        partner.code_expires = naive_utc() + timedelta(minutes=CODE_MINUTES)
        partner.code_tries = 0
        session.commit()
        return f"Номер подтверждён. Код для нового пароля: {code}. Введите его на сайте."
    session.commit()
    return "Номер подтверждён. Можно входить в кабинет."
