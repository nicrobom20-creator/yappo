"""Transactional partner mail. Gmail HTTPS send-only or certificate-verified SMTP."""

import base64
import logging
import re
import smtplib
import ssl
from email import policy
from email.errors import MessageError
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from html import escape

import httpx

from app.config import Settings, get_settings


log = logging.getLogger("yappo.partners.mail")
_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
_CODE = re.compile(r"(?<!\d)[0-9]{6}(?!\d)")
_TIMEOUT = 10


def _transport(cfg: Settings) -> tuple[str, str] | None:
    sender = cfg.smtp_from.strip() or cfg.smtp_user.strip()
    oauth = (cfg.gmail_client_id.strip(), cfg.gmail_client_secret.strip(), cfg.gmail_refresh_token.strip())
    if any(oauth):
        # Never route a partially configured OAuth account through another provider.
        sender = cfg.gmail_from.strip() or sender
        return ("gmail", sender) if sender and all(oauth) else None
    if not cfg.smtp_host.strip() or not sender or not 1 <= cfg.smtp_port <= 65535:
        return None
    if bool(cfg.smtp_user.strip()) != bool(cfg.smtp_password.strip()):
        return None
    if cfg.smtp_host.strip().lower() == "smtp.gmail.com" and not cfg.smtp_user.strip():
        return None
    return "smtp", sender


def smtp_configured() -> bool:
    """Compatibility flag for the API, independent of the chosen mail transport."""
    return _transport(get_settings()) is not None


def _message(sender: str, to: str, subject: str, body: str) -> EmailMessage:
    if any(c in value for c in ("\r", "\n", "\x00") for value in (sender, to, subject)):
        raise ValueError("Invalid mail header")
    recipient = Address(addr_spec=to)
    if not recipient.username or not recipient.domain:
        raise ValueError("Invalid recipient")
    msg = EmailMessage(policy=policy.SMTP)
    msg["From"] = sender
    addresses = msg["From"].addresses
    if len(addresses) != 1 or not addresses[0].domain or not addresses[0].username or msg["From"].defects:
        raise ValueError("Invalid sender")
    if not addresses[0].display_name:
        msg.replace_header("From", Address("Yappo", addr_spec=addresses[0].addr_spec))
    msg["To"] = recipient
    msg["Date"] = formatdate(usegmt=True)
    msg["Message-ID"] = make_msgid(domain=addresses[0].domain)

    match = _CODE.search(body)
    if match is None:
        msg["Subject"] = subject
        msg.set_content(body)
        msg.add_alternative(f'<html lang="ru"><body><p>{escape(body).replace(chr(10), "<br>")}</p></body></html>',
                            subtype="html")
        return msg

    context = f"{subject} {body}".lower()
    reset = any(key in context for key in ("парол", "сброс", "восстанов")) or body.startswith("Код:")
    title = "Смена пароля" if reset else "Подтвердите почту"
    action = ("Введите код в кабинете партнёра, чтобы задать новый пароль." if reset else
              "Введите код в кабинете партнёра, чтобы подтвердить свой адрес.")
    safety = "Никому не сообщайте код. Если вы его не запрашивали, просто проигнорируйте письмо."
    code = match.group()
    msg["Subject"] = subject if not _CODE.search(subject) else f"Yappo · {title}"
    msg.set_content(f"Yappo · Партнёрская программа\n\n{title}\n{action}\n\n{body}\n\n{safety}")
    msg.add_alternative(f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><title>{title}</title></head>
<body style="margin:0;background:#080710;font-family:Arial,sans-serif;color:#faf6f4">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#080710">
<tr><td align="center" style="padding:28px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:484px">
<tr><td style="padding:14px 0 24px;border-bottom:1px solid #3c374a;color:#dfc7ff;font-size:13px">
<strong style="font-size:23px;letter-spacing:-1px;color:#faf6f4">Yappo</strong> &nbsp; / &nbsp; Партнёрам</td></tr>
<tr><td align="center" style="padding:32px 8px 20px">
<h1 style="font:400 32px/1.1 Georgia,serif;margin:0 0 14px;color:#faf6f4">{title}</h1>
<p style="font-size:16px;line-height:24px;color:#d4cedc;margin:0">{action}</p></td></tr>
<tr><td align="center" bgcolor="#dfc7ff" style="border-radius:18px;padding:20px 4px;color:#171025">
<strong translate="no" style="font:700 36px/46px monospace;letter-spacing:5px">{code}</strong>
<div style="font-size:14px;line-height:22px">Код действует 15 минут</div></td></tr>
<tr><td align="center" style="padding:24px 12px;color:#c1bcca;font-size:14px;line-height:21px">{safety}</td></tr>
</table></td></tr></table></body></html>""", subtype="html")
    return msg


def _gmail(cfg: Settings, msg: EmailMessage) -> bool:
    # Fixed Google endpoints. Refresh tokens and passwords never enter URLs,
    # and access tokens are only used by this one send request.
    with httpx.Client(timeout=_TIMEOUT, follow_redirects=False) as client:
        response = client.post(_TOKEN_URL, data={
            "client_id": cfg.gmail_client_id.strip(),
            "client_secret": cfg.gmail_client_secret.strip(),
            "refresh_token": cfg.gmail_refresh_token.strip(),
            "grant_type": "refresh_token",
            "scope": _SEND_SCOPE,
        })
        if response.status_code != 200:
            return False
        result = response.json()
        if not isinstance(result, dict):
            return False
        token = result.get("access_token")
        if not isinstance(token, str) or not token.strip() or result.get("scope", _SEND_SCOPE) != _SEND_SCOPE:
            return False
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        sent = client.post(_SEND_URL, headers={"Authorization": f"Bearer {token}"}, json={"raw": raw})
        if sent.status_code != 200:
            return False
        data = sent.json()
        return isinstance(data, dict) and bool(data.get("id"))


def _smtp(cfg: Settings, msg: EmailMessage) -> bool:
    context = ssl.create_default_context()
    host, port = cfg.smtp_host.strip(), cfg.smtp_port
    connection = (smtplib.SMTP_SSL(host, port, timeout=_TIMEOUT, context=context) if port == 465
                  else smtplib.SMTP(host, port, timeout=_TIMEOUT))
    with connection as client:
        if port != 465:
            client.starttls(context=context)
        if cfg.smtp_user.strip():
            client.login(cfg.smtp_user.strip(), cfg.smtp_password)
        return not client.send_message(msg)


def send_email(to: str, subject: str, body: str) -> bool:
    """True means the chosen provider accepted the message, not inbox delivery."""
    cfg = get_settings()
    transport = _transport(cfg)
    if transport is None:
        log.warning("Partner mail is not configured")
        return False
    method, sender = transport
    try:
        msg = _message(sender, to, subject, body)
        accepted = _gmail(cfg, msg) if method == "gmail" else _smtp(cfg, msg)
    except (OSError, smtplib.SMTPException, MessageError, httpx.HTTPError, ValueError):
        # Exceptions can include full SMTP replies, recipients and HTTP bodies.
        accepted = False
    if not accepted:
        log.warning("Partner mail was not accepted by %s", method)
    return accepted


def _sender() -> tuple[str, str] | None:
    route = _transport(get_settings())
    if not route:
        return None
    kind, sender = route
    try:
        # Validate a single trusted, configured sender before deriving the sole
        # allowed test recipient. No address or message comes from the client.
        msg = _message(sender, "test@example.invalid", "Yappo", "Yappo")
        address = msg["From"].addresses[0].addr_spec
    except (ValueError, MessageError):
        return None
    return ("Gmail API" if kind == "gmail" else "SMTP", address)


def mail_status() -> dict:
    sender = _sender()
    if not sender:
        return {"configured": False, "provider": "", "mask": ""}
    name, host = sender[1].rsplit("@", 1)
    return {"configured": True, "provider": sender[0], "mask": name[:1] + "•••@" + host}


def send_test() -> bool:
    sender = _sender()
    if not sender:
        return False
    return send_email(sender[1], "Проверка отправки писем Yappo",
                      "Это тестовое письмо из панели Yappo. Если вы его получили, отправка из кабинета работает. "
                      "Код не требуется. Никаких данных аккаунта это письмо не меняет.")
