"""Partner cabinet accounts: email or phone, bcrypt, lockout, cookie sessions.

Passwords are at least 12 characters and must not sit in the bundled top-10k list.
Have I Been Pwned is checked by k-anonymity when the network answers; if it does
not, the local list still applies and registration continues.
"""

import hashlib
import logging
import re
import secrets
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

import bcrypt
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import naive_utc
from app.config import get_settings
from app.models import Partner, PartnerSession, User
from app.ratelimit import LOGIN_FAILS_BEFORE_LOCK

log = logging.getLogger("yappo.partners.auth")

MIN_PASSWORD = 12
LOCK_MINUTES = 15
CODE_MINUTES = 15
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
    if len(password or "") < MIN_PASSWORD:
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
    if not _EMAIL.match(email) or len(email) > 255:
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


def _fail(status: int, detail: str):
    from app.services import ServiceError

    raise ServiceError(status, detail)


def _code_hash(code: str) -> str:
    secret = get_settings().app_secret or "dev"
    return hashlib.sha256(f"{secret}:{code}".encode()).hexdigest()


def _new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def smtp_configured() -> bool:
    settings = get_settings()
    return bool((settings.smtp_host or "").strip() and (settings.smtp_from or settings.smtp_user))


def send_email(to: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if not smtp_configured():
        log.warning("Partner mail disabled because SMTP is not configured")
        return False
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from or settings.smtp_user
    message["To"] = to
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, int(settings.smtp_port or 587), timeout=10) as client:
            client.starttls()
            if settings.smtp_user:
                client.login(settings.smtp_user, settings.smtp_password or "")
            client.send_message(message)
    except (OSError, smtplib.SMTPException):
        log.warning("Partner mail could not be delivered")
        return False
    return True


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


def register_partner(session: Session, *, channel: str, password: str, email: str = "", phone: str = "", audience: int = 0) -> dict:
    title = " ".join((channel or "").split())[:128]
    if len(title) < 2:
        _fail(400, "Напишите, как называется канал")
    problem = password_error(password)
    if problem:
        _fail(400, problem)
    email_n = normalize_email(email) if (email or "").strip() else ""
    phone_n = normalize_phone(phone) if (phone or "").strip() else ""
    if bool(email_n) == bool(phone_n):
        _fail(400, "Укажите почту или телефон — что-то одно")
    if email_n and session.scalar(select(Partner.id).where(Partner.email == email_n)):
        _fail(409, "Такая почта уже зарегистрирована")
    if phone_n and session.scalar(select(Partner.id).where(Partner.phone == phone_n)):
        _fail(409, "Такой номер уже зарегистрирован")
    user = _shadow_user(session, title)
    partner = Partner(
        user_id=user.id,
        status="pending",
        channel=title,
        audience=max(0, int(audience or 0)),
        email=email_n,
        phone=phone_n,
        password_hash=hash_password(password),
    )
    session.add(partner)
    session.flush()
    result = {"partner_id": partner.id, "channel": title}
    if email_n:
        code = _new_code()
        partner.code_hash = _code_hash(code)
        partner.code_expires = naive_utc() + timedelta(minutes=CODE_MINUTES)
        partner.code_tries = 0
        sent = send_email(email_n, "Код для Yappo", f"Код подтверждения: {code}\nОн действует 15 минут.")
        result["need"] = "email" if sent or smtp_configured() else "owner"
        if not sent:
            result["hint"] = "Почта сейчас не отправляется. Заявку всё равно можно оставить — её одобрит владелец."
    else:
        token = secrets.token_urlsafe(18)
        partner.contact_token = token
        partner.contact_purpose = "verify"
        partner.code_expires = naive_utc() + timedelta(minutes=CODE_MINUTES)
        username = get_settings().bot_username.lstrip("@")
        result["need"] = "phone"
        result["link"] = f"https://t.me/{username}?start=pverify_{token}"
    session.commit()
    from app.partners import notify_owner, review_buttons

    notify_owner(f"Партнёрская заявка · {title}", review_buttons("pa", partner.id))
    result["partner_id"] = partner.id
    return result


def confirm_email(session: Session, partner: Partner, code: str) -> None:
    if partner.contact_purpose == "reset" or not partner.email:
        _fail(400, "У кабинета нет почты")
    _check_code(session, partner, code)
    partner.email_verified = True
    partner.code_hash = ""
    partner.code_expires = None
    session.commit()


def _check_code(session: Session, partner: Partner, code: str) -> None:
    if (partner.code_tries or 0) >= 5 or not partner.code_hash or not partner.code_expires or partner.code_expires < naive_utc():
        _fail(400, "Код уже не действует. Запросите новый")
    partner.code_tries = int(partner.code_tries or 0) + 1
    if not secrets.compare_digest(partner.code_hash, _code_hash((code or "").strip())):
        session.commit()
        _fail(400, "Неверный код")
    partner.code_hash = ""
    partner.code_expires = None


def login_partner(session: Session, login: str, password: str, now: datetime | None = None) -> Partner:
    moment = naive_utc(now)
    key = (login or "").strip()
    partner = None
    if "@" in key:
        partner = session.scalar(select(Partner).where(Partner.email == key.lower()))
    else:
        try:
            phone = normalize_phone(key)
        except Exception:
            phone = ""
        if phone:
            partner = session.scalar(select(Partner).where(Partner.phone == phone))
    if partner is not None and partner.locked_until and partner.locked_until > moment:
        _fail(429, "Вход временно закрыт после нескольких ошибок. Попробуйте позже")
    if partner is None or not password_matches(password, partner.password_hash or ""):
        if partner is not None:
            _register_failure(partner, moment)
            session.commit()
        _fail(401, "Неверная почта, телефон или пароль")
    partner.failed_logins = 0
    partner.locked_until = None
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


def request_email_code(session: Session, email: str, purpose: str) -> None:
    partner = session.scalar(select(Partner).where(Partner.email == normalize_email(email)))
    if partner is None:
        return
    code = _new_code()
    partner.code_hash = _code_hash(code)
    partner.code_expires = naive_utc() + timedelta(minutes=CODE_MINUTES)
    partner.code_tries = 0
    partner.contact_purpose = purpose
    session.commit()
    send_email(partner.email, "Код для Yappo", f"Код: {code}\nОн действует 15 минут.")


def reset_with_code(session: Session, login: str, code: str, password: str) -> None:
    problem = password_error(password)
    if problem:
        _fail(400, problem)
    partner = session.scalar(select(Partner).where(Partner.email == (login or "").strip().lower()))
    if partner is None:
        try:
            partner = session.scalar(select(Partner).where(Partner.phone == normalize_phone(login)))
        except Exception:
            partner = None
    if partner is None or partner.contact_purpose != "reset":
        _fail(400, "Код не подошёл")
    _check_code(session, partner, code)
    partner.password_hash = hash_password(password)
    session.query(PartnerSession).filter_by(partner_id=partner.id).delete()
    partner.contact_token = ""
    partner.pending_chat = None
    partner.contact_purpose = ""
    partner.code_hash = ""
    partner.failed_logins = 0
    partner.locked_until = None
    session.commit()


def phone_link(session: Session, partner: Partner, purpose: str) -> str:
    token = secrets.token_urlsafe(18)
    partner.contact_token = token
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
