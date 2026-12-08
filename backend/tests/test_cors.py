from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def test_cors_preflight_allows_configured_frontend_origin():
    origin = settings.CORS_ALLOW_ORIGINS[0]
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/users/login",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "POST" in response.headers["access-control-allow-methods"]
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed_headers
    assert "content-type" in allowed_headers


def test_cors_does_not_reflect_unconfigured_origin():
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/users/login",
            headers={
                "Origin": "https://untrusted.invalid",
                "Access-Control-Request-Method": "POST",
            },
        )

    assert "access-control-allow-origin" not in response.headers
