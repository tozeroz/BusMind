from __future__ import annotations

import smtplib
from email import message_from_string

import pytest

from app.core.config import settings
from app.services import email_service
from app.services.email_service import (
    EmailServiceConfigError,
    EmailServiceError,
    check_smtp_connection,
    generate_verification_code,
    send_verification_code,
)


class FakeSMTP:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.logged_in = False
        self.started_tls = False
        self.sent = []
        self.noop_called = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def ehlo(self):
        return 250, b"ok"

    def starttls(self, context=None):
        self.started_tls = True
        return 220, b"ready"

    def login(self, username, auth_code):
        self.logged_in = True
        assert username == "sender@qq.com"
        assert auth_code == "not-a-real-auth-code"
        return 235, b"ok"

    def noop(self):
        self.noop_called = True
        return 250, b"ok"

    def sendmail(self, from_addr, to_addrs, message):
        self.sent.append((from_addr, to_addrs, message))
        return {}


def _configure(monkeypatch, *, use_ssl: bool):
    monkeypatch.setattr(settings, "QQ_MAIL_HOST", "smtp.qq.com")
    monkeypatch.setattr(settings, "QQ_MAIL_PORT", 465 if use_ssl else 587)
    monkeypatch.setattr(settings, "QQ_MAIL_USE_SSL", use_ssl)
    monkeypatch.setattr(settings, "QQ_MAIL_TIMEOUT_SECONDS", 3)
    monkeypatch.setattr(settings, "QQ_MAIL_USERNAME", "sender@qq.com")
    monkeypatch.setattr(settings, "QQ_MAIL_AUTH_CODE", "not-a-real-auth-code")


def test_generate_verification_code_is_six_digits():
    code = generate_verification_code()
    assert len(code) == 6
    assert code.isdigit()


def test_generate_verification_code_rejects_non_positive_length():
    with pytest.raises(ValueError):
        generate_verification_code(0)


def test_check_smtp_connection_uses_ssl_without_sending(monkeypatch):
    _configure(monkeypatch, use_ssl=True)
    fake = FakeSMTP()
    monkeypatch.setattr(email_service.smtplib, "SMTP_SSL", lambda *a, **kw: fake)

    check_smtp_connection()

    assert fake.logged_in is True
    assert fake.noop_called is True
    assert fake.sent == []


def test_send_verification_code_uses_starttls(monkeypatch):
    _configure(monkeypatch, use_ssl=False)
    fake = FakeSMTP()
    monkeypatch.setattr(email_service.smtplib, "SMTP", lambda *a, **kw: fake)

    code = send_verification_code("receiver@example.com", code="123456")

    assert code == "123456"
    assert fake.started_tls is True
    assert fake.logged_in is True
    assert len(fake.sent) == 1
    assert fake.sent[0][1] == ["receiver@example.com"]
    message = message_from_string(fake.sent[0][2])
    body = message.get_payload(0).get_payload(decode=True).decode("utf-8")
    assert "123456" in body


def test_send_verification_code_uses_ssl(monkeypatch):
    _configure(monkeypatch, use_ssl=True)
    fake = FakeSMTP()
    monkeypatch.setattr(email_service.smtplib, "SMTP_SSL", lambda *a, **kw: fake)

    send_verification_code("receiver@example.com", code="654321")

    assert fake.started_tls is False
    assert len(fake.sent) == 1


def test_smtp_missing_configuration_fails_before_connect(monkeypatch):
    monkeypatch.setattr(settings, "QQ_MAIL_USERNAME", "")
    monkeypatch.setattr(settings, "QQ_MAIL_AUTH_CODE", "")

    with pytest.raises(EmailServiceConfigError):
        check_smtp_connection()


def test_smtp_authentication_error_is_wrapped(monkeypatch):
    _configure(monkeypatch, use_ssl=True)

    class BrokenSMTP(FakeSMTP):
        def login(self, username, auth_code):
            raise smtplib.SMTPServerDisconnected("server disconnected")

    monkeypatch.setattr(email_service.smtplib, "SMTP_SSL", lambda *a, **kw: BrokenSMTP())

    with pytest.raises(EmailServiceError, match="QQ Mail SMTP is unavailable"):
        check_smtp_connection()
