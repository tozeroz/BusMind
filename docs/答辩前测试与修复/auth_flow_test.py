"""后端登录/注册/鉴权/收藏流程的隔离集成验证（SQLite 内存库，不写共享 MySQL）。

说明：这是模拟数据库上的接口级验证，不等于生产 MySQL 上的真实账号联调。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.dependencies import auth as auth_module
from app.main import app
from app.models.user import Base, EmailVerificationCode, QueryHistory, User

HERE = Path(__file__).resolve().parent
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(
    engine,
    tables=[User.__table__, EmailVerificationCode.__table__, QueryHistory.__table__],
)
Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def override_get_db():
    db = Session()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[auth_module.get_db] = override_get_db
client = TestClient(app)

rows: list[dict] = []


def record(name: str, response, extra: dict | None = None) -> None:
    entry = {
        "name": name,
        "http": response.status_code,
        "code": response.json().get("code") if response.content else None,
        "message": (response.json().get("message") if response.content else None),
        "detail": (response.json().get("detail") if response.content else None),
        **(extra or {}),
    }
    rows.append(entry)
    print(json.dumps(entry, ensure_ascii=False)[:600], flush=True)


# 预置验证码（模拟已收到邮件）
with Session() as db:
    db.add(EmailVerificationCode(
        email="diag@example.com",
        code_hash=hashlib.sha256("123456".encode()).hexdigest(),
        purpose="register",
        expires_at=datetime.now() + timedelta(minutes=5),
    ))
    db.commit()

register_body = {
    "username": "diaguser",
    "password": "password123",
    "password_confirm": "password123",
    "email": "diag@example.com",
    "verification_code": "123456",
    "nickname": "诊断用户",
}
response = client.post("/api/v1/users/register", json=register_body)
record("register_ok", response, {"username": (response.json().get("data") or {}).get("username")})

response = client.post("/api/v1/users/register", json=register_body)
record("register_duplicate_username", response)

response = client.post("/api/v1/users/login", json={
    "username": "diaguser", "password": "password123"})
data = response.json().get("data") or {}
token = data.get("access_token")
record("login_ok", response, {"role": (data.get("user") or {}).get("role"),
                              "has_token": bool(token)})

response = client.post("/api/v1/users/login", json={
    "username": "diaguser", "password": "wrong-password"})
record("login_wrong_password", response)

headers = {"Authorization": f"Bearer {token}"}
response = client.get("/api/v1/users/me", headers=headers)
record("me_ok", response, {"user": (response.json().get("data") or {}).get("user")})

response = client.get("/api/v1/users/me")
record("me_without_token", response)

response = client.post("/api/v1/users/me/favorites", headers=headers,
                       json={"favorite_type": "line", "target_id": 854, "target_name": "Bus 854"})
record("favorite_add", response)
favorite_id = (response.json().get("data") or {}).get("favorite_id")
response = client.get("/api/v1/users/me/favorites", headers=headers)
record("favorite_list", response, {"total": (response.json().get("data") or {}).get("total")})
if favorite_id:
    response = client.delete(f"/api/v1/users/me/favorites/{favorite_id}", headers=headers)
    record("favorite_delete", response)
response = client.get("/api/v1/users/me/query-history", headers=headers)
record("query_history_empty", response, {"total": (response.json().get("data") or {}).get("total")})

# 管理员鉴权：把同一用户提升为 admin 后验证 200/403 行为
with Session() as db:
    user = db.query(User).filter(User.username == "diaguser").first()
    user.role = "admin"
    db.commit()
response = client.post("/api/v1/users/login", json={
    "username": "diaguser", "password": "password123"})
admin_token = (response.json().get("data") or {}).get("access_token")
admin_headers = {"Authorization": f"Bearer {admin_token}"}
response = client.get("/api/v1/admin/lta/bus-arrival/scheduler-status", headers=admin_headers)
record("admin_scheduler_status", response,
       {"status_keys": list((response.json().get("data") or {}).keys())})

with Session() as db:
    user = db.query(User).filter(User.username == "diaguser").first()
    user.role = "passenger"
    db.commit()
response = client.post("/api/v1/users/login", json={
    "username": "diaguser", "password": "password123"})
passenger_token = (response.json().get("data") or {}).get("access_token")
response = client.get("/api/v1/admin/lta/bus-arrival/scheduler-status",
                      headers={"Authorization": f"Bearer {passenger_token}"})
record("admin_endpoint_passenger_forbidden", response)

(HERE / "evidence/auth-flow.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

