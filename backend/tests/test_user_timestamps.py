from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.time_utils import utc_now_naive
from app.models.user import EmailVerificationCode, User
from app.schemas.user_schema import UserLoginRequest, UserRegisterRequest
from app.services.user_service import login_user, register_user


def _build_session() -> Session:
    # Only the user tables are needed here; creating the full metadata would
    # hit the MySQL-only HOUR() generated column in passenger_flow_trend.
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    User.__table__.create(engine)
    EmailVerificationCode.__table__.create(engine)
    return Session(engine)


def _seed_code(session: Session, email: str, code: str = "123456") -> None:
    session.add(
        EmailVerificationCode(
            email=email,
            code_hash=hashlib.sha256(code.encode()).hexdigest(),
            purpose="register",
            expires_at=utc_now_naive() + timedelta(minutes=5),
            created_at=utc_now_naive(),
        )
    )
    session.commit()


def _register(session: Session, username: str, email: str):
    return register_user(
        session,
        UserRegisterRequest(
            username=username,
            password="testpassword123",
            password_confirm="testpassword123",
            email=email,
            verification_code="123456",
            nickname="Time Tester",
        ),
    )


def test_created_at_and_last_login_at_are_stored_as_utc() -> None:
    session = _build_session()
    _seed_code(session, "time@example.com")

    registered = _register(session, "timeuser", "time@example.com")
    session.commit()
    login = login_user(
        session,
        UserLoginRequest(username="timeuser", password="testpassword123"),
    )

    stored = session.query(User).filter(User.username == "timeuser").one()
    utc_now = datetime.now(timezone.utc).replace(tzinfo=None)
    assert abs((stored.created_at - utc_now).total_seconds()) < 60
    assert abs((stored.last_login_at - utc_now).total_seconds()) < 60
    assert stored.created_at.tzinfo is None
    assert stored.last_login_at.tzinfo is None

    # The API/DTO representation carries an explicit Asia/Shanghai offset so the
    # browser renders both fields in the same timezone.
    created_json = registered.model_dump(mode="json")["created_at"]
    login_json = login.user.model_dump(mode="json")
    assert created_json.endswith("+08:00")
    assert login_json["created_at"].endswith("+08:00")
    assert login_json["last_login_at"].endswith("+08:00")

    created_at = datetime.fromisoformat(created_json)
    last_login_at = datetime.fromisoformat(login_json["last_login_at"])
    assert abs((last_login_at - created_at).total_seconds()) < 60

    session.close()
