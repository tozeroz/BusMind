from __future__ import annotations

import sys
import os
import sqlite3
from datetime import datetime, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.api.v1.dependencies import (
    get_ai_service,
    get_recommendation_service,
    get_transit_gateway,
)
from app.api.v1.intelligence_router import router
from app.core.exception_handlers import register_intelligence_exception_handlers
from app.services.ai_service import AiTravelService
from app.services.intelligence_gateway import (
    DemoIntelligenceGateway,
    configure_intelligence_gateway,
    get_intelligence_gateway,
)
from app.services.simulation_service import simulation_state_store


def _sqlite_hour(value):
    """Emulate MySQL HOUR() for SQLite test databases."""
    if value is None:
        return None
    if isinstance(value, (datetime, time)):
        return value.hour
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).hour
    except ValueError:
        # SQLite may pass a date/time string with a format not accepted by
        # fromisoformat; keep the fallback deliberately narrow and explicit.
        text = str(value)
        for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(text[:19], pattern).hour
            except ValueError:
                continue
        raise ValueError(f"Unsupported datetime value for HOUR(): {text!r}")


@event.listens_for(Engine, "connect")
def _register_sqlite_hour_function(dbapi_connection, _connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        dbapi_connection.create_function("HOUR", 1, _sqlite_hour, deterministic=True)


class AiTravelServiceWithoutApiKey(AiTravelService):
    """Test-only service that behaves as if no DeepSeek key were configured."""

    @staticmethod
    def _build_default_client():
        return None


@pytest.fixture(autouse=True)
def reset_service_b_state():
    simulation_state_store.clear()
    configure_intelligence_gateway(DemoIntelligenceGateway())
    yield
    simulation_state_store.clear()
    configure_intelligence_gateway(DemoIntelligenceGateway())


def _build_intelligence_test_app() -> FastAPI:
    application = FastAPI()
    register_intelligence_exception_handlers(application)
    application.include_router(router, prefix="/api/v1")
    application.dependency_overrides[get_transit_gateway] = get_intelligence_gateway
    return application


@pytest.fixture()
def app() -> FastAPI:
    return _build_intelligence_test_app()


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture()
def client_without_deepseek(app: FastAPI):
    """Return a client whose AI dependency never reads the real .env API key."""

    app.dependency_overrides[get_ai_service] = lambda: AiTravelServiceWithoutApiKey(
        get_recommendation_service()
    )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_ai_service, None)


@pytest.fixture()
def admin_client():
    """Client authenticated as an admin for protected simulation endpoints."""
    from app.dependencies.auth import get_current_user
    from app.models.user import User

    app = _build_intelligence_test_app()
    admin = User(
        user_id=9_900_001,
        username="pytest_admin",
        password_hash="not-used-in-this-fixture",
        role="admin",
        status="active",
    )
    app.dependency_overrides[get_current_user] = lambda: admin
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def passenger_client():
    """Client authenticated as a normal passenger for authorization tests."""
    from app.dependencies.auth import get_current_user
    from app.models.user import User

    app = _build_intelligence_test_app()
    passenger = User(
        user_id=9_900_002,
        username="pytest_passenger",
        password_hash="not-used-in-this-fixture",
        role="passenger",
        status="active",
    )
    app.dependency_overrides[get_current_user] = lambda: passenger
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def anonymous_client():
    """Client with no identity override for 401 regression tests."""
    app = _build_intelligence_test_app()
    with TestClient(app) as test_client:
        yield test_client
