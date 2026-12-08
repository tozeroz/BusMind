from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.admin.router import router as admin_router
from app.api.v1.user.user_api import router as user_router
from app.core.exception_handlers import register_intelligence_exception_handlers
from app.dependencies.auth import get_current_user


def _build_app() -> FastAPI:
    application = FastAPI()
    register_intelligence_exception_handlers(application)
    application.include_router(admin_router, prefix="/api/v1")
    application.include_router(user_router, prefix="/api/v1")
    return application


def _envelope_assertions(body: dict, expected_code: int) -> None:
    assert body["code"] == expected_code
    assert body["data"] is None
    assert body["trace_id"].startswith("req_")
    assert body["timestamp"]
    assert "detail" not in body


def test_missing_token_returns_unified_401_envelope() -> None:
    client = TestClient(_build_app())

    response = client.get("/api/v1/users/me")

    assert response.status_code == 401
    body = response.json()
    _envelope_assertions(body, 40100)
    assert "登录" in body["message"]


def test_passenger_gets_unified_403_envelope() -> None:
    app = _build_app()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        user_id=2,
        username="passenger",
        role="passenger",
        status="active",
    )
    client = TestClient(app)

    response = client.get("/api/v1/admin/lta/bus-arrival/scheduler-status")

    assert response.status_code == 403
    body = response.json()
    _envelope_assertions(body, 40300)
    assert "管理员" in body["message"]


def test_admin_can_reach_admin_route() -> None:
    app = _build_app()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        user_id=1,
        username="admin",
        role="admin",
        status="active",
    )
    client = TestClient(app)

    response = client.get("/api/v1/admin/lta/bus-arrival/scheduler-status")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["enabled"] in (True, False)
