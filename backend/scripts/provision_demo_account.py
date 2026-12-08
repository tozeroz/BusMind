from __future__ import annotations

"""Create one demo account without relying on SMTP delivery.

Required environment variables:
  BUSMIND_DEMO_USERNAME
  BUSMIND_DEMO_EMAIL
  BUSMIND_DEMO_PASSWORD
Optional:
  BUSMIND_DEMO_NICKNAME (default: 答辩演示账号)
  BUSMIND_DEMO_ROLE (passenger or admin; default: passenger)

This script writes to the configured MySQL database. It refuses SQLite and
requires --confirm-write so it cannot be run accidentally.
"""

import argparse
import hashlib
import os
from datetime import datetime, timedelta
from pathlib import Path
import secrets
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import IntegrityError, SQLAlchemyError  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.models.user import EmailVerificationCode, User  # noqa: E402
from app.schemas.user_schema import UserRegisterRequest  # noqa: E402
from app.services.user_service import register_user  # noqa: E402


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Environment variable {name} is required")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision one BusMind demo account")
    parser.add_argument(
        "--confirm-write",
        action="store_true",
        help="confirm that the configured MySQL database may be modified",
    )
    args = parser.parse_args()

    if not args.confirm_write:
        parser.error("refusing to write; rerun with --confirm-write after checking .env")

    try:
        username = _required_env("BUSMIND_DEMO_USERNAME")
        email = _required_env("BUSMIND_DEMO_EMAIL").lower()
        password = _required_env("BUSMIND_DEMO_PASSWORD")
        nickname = os.getenv("BUSMIND_DEMO_NICKNAME", "答辩演示账号").strip()
        role = os.getenv("BUSMIND_DEMO_ROLE", "passenger").strip().lower()
        if role not in {"passenger", "admin"}:
            raise ValueError("BUSMIND_DEMO_ROLE must be passenger or admin")
        if not 4 <= len(username) <= 32:
            raise ValueError("BUSMIND_DEMO_USERNAME must be 4-32 characters")
        if not 8 <= len(password) <= 64:
            raise ValueError("BUSMIND_DEMO_PASSWORD must be 8-64 characters")

        database_url = make_url(settings.DATABASE_URL)
        if database_url.get_backend_name() != "mysql":
            raise RuntimeError(
                "Refusing to provision accounts: DATABASE_URL must point to the intended MySQL database"
            )

        engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        try:
            with SessionLocal() as db:
                # Check before inserting any temporary verification record.
                if db.query(User).filter(User.username == username).first():
                    raise ValueError("Username already exists; no account was changed")
                if db.query(User).filter(User.email == email).first():
                    raise ValueError("Email already registered; no account was changed")

                # The code is generated and consumed locally; no email is sent.
                plain_code = f"{secrets.randbelow(1_000_000):06d}"
                db.add(
                    EmailVerificationCode(
                        email=email,
                        code_hash=hashlib.sha256(plain_code.encode("utf-8")).hexdigest(),
                        purpose="register",
                        expires_at=datetime.now() + timedelta(minutes=5),
                    )
                )
                db.commit()

                request = UserRegisterRequest(
                    username=username,
                    password=password,
                    password_confirm=password,
                    email=email,
                    verification_code=plain_code,
                    nickname=nickname,
                )
                created = register_user(db, request)

                if role == "admin":
                    account = db.query(User).filter(User.user_id == created.user_id).one()
                    account.role = "admin"
                    db.commit()

                print("account_created: true")
                print(f"user_id: {created.user_id}")
                print(f"username: {created.username}")
                print(f"role: {role}")
                print("password: [not displayed]")
                print("email: [not displayed]")
                return 0
        finally:
            engine.dispose()
    except (ValueError, RuntimeError) as exc:
        print(f"account_created: false\nreason: {exc}")
        return 2
    except IntegrityError:
        print("account_created: false\nreason: database uniqueness constraint rejected the account")
        return 3
    except SQLAlchemyError as exc:
        print(f"account_created: false\nreason: database error ({type(exc).__name__})")
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
