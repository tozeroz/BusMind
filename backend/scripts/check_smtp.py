from __future__ import annotations

"""Check QQ Mail SMTP configuration and authentication without sending mail."""

import argparse
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings  # noqa: E402
from app.services.email_service import (  # noqa: E402
    EmailServiceConfigError,
    EmailServiceError,
    check_smtp_connection,
    send_verification_code,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check BusMind QQ Mail SMTP")
    parser.add_argument(
        "--send-test",
        action="store_true",
        help="send exactly one test verification email to --recipient",
    )
    parser.add_argument("--recipient", help="recipient required only with --send-test")
    args = parser.parse_args()

    print(f"smtp_host: {settings.QQ_MAIL_HOST}")
    print(f"smtp_port: {settings.QQ_MAIL_PORT}")
    print(f"smtp_security: {'SSL' if settings.QQ_MAIL_USE_SSL else 'STARTTLS'}")
    print(f"smtp_username_configured: {bool(settings.QQ_MAIL_USERNAME)}")
    print(f"smtp_auth_code_configured: {bool(settings.QQ_MAIL_AUTH_CODE)}")

    if args.send_test and not args.recipient:
        parser.error("--recipient is required when --send-test is supplied")

    try:
        check_smtp_connection()
        print("smtp_authentication: ok")
        if args.send_test:
            send_verification_code(args.recipient)
            print("test_email: sent (verification code is not printed)")
        else:
            print("test_email: not sent; use --send-test only when a real email test is intended")
        return 0
    except EmailServiceConfigError as exc:
        print(f"smtp_authentication: not_configured ({exc})")
        return 2
    except EmailServiceError as exc:
        print(f"smtp_authentication: failed ({exc})")
        print("next_step: verify QQ Mail SMTP service switch, regenerate authorization code, and check TLS mode")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
