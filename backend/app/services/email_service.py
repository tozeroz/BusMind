from __future__ import annotations

from contextlib import contextmanager
import logging
import secrets
import smtplib
import ssl
from collections.abc import Iterator
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailServiceError(Exception):
    """Raised when email sending or SMTP verification fails."""


class EmailServiceConfigError(EmailServiceError):
    """Raised when required QQ Mail SMTP configuration is missing."""


def _mask_email(email: str) -> str:
    """Return an email address safe for logs."""
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        return f"{local[0]}***@{domain}"
    return f"{local[:2]}***@{domain}"


def generate_verification_code(length: int = 6) -> str:
    """Generate a cryptographically random numeric verification code."""
    if length <= 0:
        raise ValueError("Verification code length must be positive")
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def _ensure_smtp_configured() -> None:
    missing = [
        name
        for name, value in (
            ("QQ_MAIL_HOST", settings.QQ_MAIL_HOST),
            ("QQ_MAIL_USERNAME", settings.QQ_MAIL_USERNAME),
            ("QQ_MAIL_AUTH_CODE", settings.QQ_MAIL_AUTH_CODE),
        )
        if not value or not str(value).strip()
    ]
    if missing:
        raise EmailServiceConfigError(
            "Missing SMTP configuration: " + ", ".join(missing)
        )
    if not 1 <= int(settings.QQ_MAIL_PORT) <= 65535:
        raise EmailServiceConfigError("QQ_MAIL_PORT must be between 1 and 65535")


@contextmanager
def _smtp_connection() -> Iterator[smtplib.SMTP]:
    """Open an encrypted SMTP connection using the configured TLS mode."""
    tls_context = ssl.create_default_context()
    timeout = max(1, int(settings.QQ_MAIL_TIMEOUT_SECONDS))

    if settings.QQ_MAIL_USE_SSL:
        with smtplib.SMTP_SSL(
            settings.QQ_MAIL_HOST,
            settings.QQ_MAIL_PORT,
            timeout=timeout,
            context=tls_context,
        ) as server:
            yield server
        return

    with smtplib.SMTP(
        settings.QQ_MAIL_HOST,
        settings.QQ_MAIL_PORT,
        timeout=timeout,
    ) as server:
        server.ehlo()
        server.starttls(context=tls_context)
        server.ehlo()
        yield server


def _raise_smtp_error(exc: Exception, *, operation: str) -> EmailServiceError:
    # Do not log SMTP response text: some providers include account details in it.
    logger.warning(
        "QQ Mail SMTP %s failed (error_type=%s)",
        operation,
        type(exc).__name__,
    )
    return EmailServiceError(
        "QQ Mail SMTP is unavailable. Check the mailbox SMTP switch, "
        "authorization code, host, port, and TLS mode."
    )


def check_smtp_connection() -> None:
    """Verify SMTP connectivity and authentication without sending an email."""
    _ensure_smtp_configured()
    try:
        with _smtp_connection() as server:
            server.login(settings.QQ_MAIL_USERNAME, settings.QQ_MAIL_AUTH_CODE)
            server.noop()
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        raise _raise_smtp_error(exc, operation="connection/authentication") from exc


def send_verification_code(email: str, code: str | None = None) -> str:
    """Send a registration code via QQ Mail and return the code for hashing.

    QQ Mail commonly supports implicit TLS on port 465 and STARTTLS on port 587.
    Select the matching mode with QQ_MAIL_USE_SSL and QQ_MAIL_PORT.
    """
    _ensure_smtp_configured()

    if code is None:
        code = generate_verification_code()

    expire_minutes = settings.EMAIL_CODE_EXPIRE_MINUTES
    msg = MIMEMultipart("alternative")
    msg["From"] = formataddr((settings.QQ_MAIL_FROM_NAME, settings.QQ_MAIL_USERNAME))
    msg["To"] = email
    msg["Subject"] = "BusMind 注册验证码"

    body = (
        f"您好，\n\n"
        f"您的 BusMind 注册验证码是：{code}\n\n"
        f"验证码有效期为 {expire_minutes} 分钟，请尽快完成验证。\n\n"
        f"如果这不是您本人的操作，请忽略此邮件。\n\n"
        f"此致\n"
        f"BusMind 团队\n"
    )
    msg.attach(MIMEText(body, "plain", "utf-8"))

    try:
        with _smtp_connection() as server:
            server.login(settings.QQ_MAIL_USERNAME, settings.QQ_MAIL_AUTH_CODE)
            server.sendmail(settings.QQ_MAIL_USERNAME, [email], msg.as_string())
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        raise _raise_smtp_error(exc, operation="message delivery") from exc

    logger.info("Verification code sent to %s", _mask_email(email))
    return code
