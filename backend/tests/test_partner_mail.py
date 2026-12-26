"""Outbound mail checks use an HTTP mock transport and fake SMTP connections."""
import base64
import json
import logging
import smtplib
import ssl
from email import policy
from email.parser import BytesParser
from unittest.mock import MagicMock
from urllib.parse import parse_qs

import httpx
import pytest

from app import partner_mail as mail
from app.config import Settings


TO = "reader@example.test"
FROM = "sender@example.test"
CODE = "001245"
VERIFY = f"Код подтверждения: {CODE}\nОн действует 15 минут."
RESET = f"Код: {CODE}\nОн действует 15 минут."
SCOPE = "https://www.googleapis.com/auth/gmail.send"
OAUTH = dict(gmail_client_id="oauth-client-id", gmail_client_secret="oauth-secret",
             gmail_refresh_token="oauth-refresh", gmail_from=FROM)


@pytest.fixture
def cfg(monkeypatch):
    cfg = Settings(_env_file=None, smtp_host="", smtp_port=587, smtp_user="", smtp_password="", smtp_from="",
                   gmail_client_id="", gmail_client_secret="", gmail_refresh_token="", gmail_from="")
    monkeypatch.setattr(mail, "get_settings", lambda: cfg)

    def unexpected(*args, **kwargs):
        pytest.fail("Unexpected network transport")

    monkeypatch.setattr(mail.smtplib, "SMTP", unexpected)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", unexpected)
    monkeypatch.setattr(mail.httpx, "Client", unexpected)
    return cfg


# Preserve the real client class for exercising request serialization through MockTransport.
_HTTP_CLIENT = httpx.Client


def _mock_gmail(cfg, monkeypatch, handler):
    for name, value in OAUTH.items():
        setattr(cfg, name, value)

    def fake_client(**opts):
        assert not opts["follow_redirects"] and opts.get("verify", True)
        return _HTTP_CLIENT(transport=httpx.MockTransport(handler), **opts)

    monkeypatch.setattr(mail.httpx, "Client", fake_client)


def _assert_template(message, title):
    assert message.get_content_type() == "multipart/alternative"
    assert message["To"].addresses[0].addr_spec == TO
    assert message["From"].addresses[0].addr_spec == FROM
    assert CODE not in str(message["Subject"])
    assert [part.get_content_type() for part in message.iter_parts()] == ["text/plain", "text/html"]
    for part in message.iter_parts():
        body = part.get_content()
        assert "Yappo" in body and title in body and body.count(CODE) == 1
        assert "15 минут" in body and "Никому не сообщайте" in body


@pytest.mark.parametrize("port", [465, 587])
def test_gmail_smtp_uses_verified_tls_before_login(monkeypatch, cfg, port):
    cfg.smtp_host, cfg.smtp_user, cfg.smtp_password, cfg.smtp_port = "smtp.gmail.com", FROM, "private-value", port
    transport = MagicMock()
    server = transport.return_value.__enter__.return_value
    server.send_message.return_value = {}
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL" if port == 465 else "SMTP", transport)
    assert mail.smtp_configured() and mail.send_email(TO, "Код для Yappo", VERIFY)
    assert transport.call_args.args == ("smtp.gmail.com", port)
    expected = ["starttls", "login", "send_message"] if port == 587 else ["login", "send_message"]
    assert [call[0] for call in server.method_calls] == expected
    tls = (transport if port == 465 else server.starttls).call_args.kwargs["context"]
    assert tls.check_hostname and tls.verify_mode == ssl.CERT_REQUIRED
    _assert_template(server.send_message.call_args.args[0], "Подтвердите почту")
    assert FROM not in repr(cfg) and cfg.smtp_password not in repr(cfg)


def test_failed_starttls_never_authenticates_or_logs_mail_contents(monkeypatch, cfg, caplog):
    cfg.smtp_host, cfg.smtp_user, cfg.smtp_password = "smtp.gmail.com", FROM, "private-value"
    transport = MagicMock()
    server = transport.return_value.__enter__.return_value
    server.starttls.side_effect = smtplib.SMTPNotSupportedError(f"{TO} {FROM} {CODE} {cfg.smtp_password}")
    monkeypatch.setattr(mail.smtplib, "SMTP", transport)
    assert not mail.send_email(TO, "Код для Yappo", VERIFY)
    server.login.assert_not_called()
    server.send_message.assert_not_called()
    assert all(value not in caplog.text for value in (TO, FROM, CODE, cfg.smtp_password))


def test_https_oauth_uses_only_gmail_send_and_no_secrets_in_urls(cfg, monkeypatch):
    requests = []

    def respond(request):
        requests.append(request)
        assert request.method == "POST"
        if len(requests) == 1:
            assert str(request.url) == "https://oauth2.googleapis.com/token"
            assert parse_qs(request.content.decode()) == {
                "grant_type": ["refresh_token"], "scope": [SCOPE], "client_id": [cfg.gmail_client_id],
                "client_secret": [cfg.gmail_client_secret], "refresh_token": [cfg.gmail_refresh_token],
            }
            return httpx.Response(200, json={"scope": SCOPE, "access_token": "private-token"})
        assert str(request.url) == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
        assert request.headers["Authorization"] == "Bearer private-token"
        wire = base64.urlsafe_b64decode(json.loads(request.read())["raw"])
        message = BytesParser(policy=policy.default).parsebytes(wire)
        _assert_template(message, "Смена пароля")
        return httpx.Response(200, json={"id": "test-provider-id"})

    _mock_gmail(cfg, monkeypatch, respond)
    assert mail.smtp_configured() and mail.send_email(TO, "Код для Yappo", RESET)
    assert len(requests) == 2 and all(value not in repr(cfg) for value in OAUTH.values())


@pytest.mark.parametrize("failure", ["oauth", "extra_scope", "redirect", "send", "timeout"])
def test_failed_gmail_does_not_log_private_details_or_fall_back_to_smtp(cfg, monkeypatch, caplog, failure):
    caplog.set_level(logging.DEBUG)
    cfg.smtp_host, cfg.smtp_user, cfg.smtp_password = "smtp.gmail.com", FROM, "private-value"
    calls = []
    private = [TO, CODE, "private-token", cfg.smtp_password, *OAUTH.values()]
    payload = " ".join(private)

    def respond(request):
        calls.append(request)
        if failure == "oauth":
            return httpx.Response(400, text=payload)
        if failure == "extra_scope":
            return httpx.Response(200, json={"scope": SCOPE + " other", "access_token": "private-token"})
        if failure == "redirect":
            return httpx.Response(307, headers={"Location": "https://example.test/other"})
        if len(calls) == 1:
            return httpx.Response(200, json={"access_token": "private-token"})
        if failure == "timeout":
            raise httpx.TimeoutException(payload)
        return httpx.Response(403, text=payload)

    _mock_gmail(cfg, monkeypatch, respond)
    assert not mail.send_email(TO, "Код для Yappo", VERIFY)
    assert len(calls) == (2 if failure in ("send", "timeout") else 1)
    assert all(value not in caplog.text for value in private)


def test_disabled_and_incomplete_credentials_or_invalid_headers_never_send(cfg):
    assert not mail.smtp_configured()
    assert not mail.send_email(TO, "Код для Yappo", VERIFY)
    cfg.smtp_host = "smtp.gmail.com"
    cfg.smtp_user = FROM
    assert not mail.smtp_configured()
    cfg.smtp_password = "private-value"
    for to in ("", "user", "a,b@example.test", TO + "\r\nBcc: other@example.test"):
        assert not mail.send_email(to, "Код для Yappo", VERIFY)
    assert not mail.send_email(TO, "Subject\nBcc: other@example.test", VERIFY)
    cfg.gmail_client_secret = "partial-oauth"
    assert not mail.smtp_configured()
    assert not mail.send_email(TO, "Код для Yappo", VERIFY)
