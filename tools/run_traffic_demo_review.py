"""UI acceptance harness: actual transit data, isolated local account/history.

Never deploy this file. The normal demo uses tools/dev/start-traffic-demo.ps1.
"""
import json
from pathlib import Path
import os
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
os.environ["BUSMIND_TRAFFIC_REPLAY_FILE"] = str(ROOT / "data/raw/traffic-demo/orchard.json")
import uvicorn
from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.dependencies.auth import get_db, get_password_hash
from app.db.session import SessionLocal
from app.models.user import User, QueryHistory
from app.api.v1.user import user_api

directory = ROOT / ".tmp/traffic-demo-review"
directory.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{(directory / 'accounts.sqlite3').as_posix()}", connect_args={"check_same_thread": False})
User.__table__.create(engine, checkfirst=True)
QueryHistory.__table__.create(engine, checkfirst=True)
ReviewSession = sessionmaker(bind=engine, expire_on_commit=False)
credentials_file = directory / "login.json"
if credentials_file.exists():
    credentials = json.loads(credentials_file.read_text(encoding="utf-8"))
else:
    credentials = {"username": "traffic_demo_review", "password": secrets.token_urlsafe(18)}
    credentials_file.write_text(json.dumps(credentials), encoding="utf-8")
with ReviewSession() as db:
    if not db.query(User).filter_by(username=credentials["username"]).first():
        db.add(User(username=credentials["username"], password_hash=get_password_hash(credentials["password"]),
            nickname="道路热力演示验收", role="passenger", status="active"))
        db.commit()


def review_db(request: Request):
    isolated = request.url.path.startswith(("/api/v1/users", "/api/v1/ai", "/api/v1/recommend-routes"))
    with (ReviewSession() if isolated else SessionLocal()) as db:
        yield db


class NoCollector:
    def trigger_once(self, **kwargs):
        return "disabled_for_isolated_review"


app.dependency_overrides[get_db] = review_db
user_api.get_default_scheduler = lambda: NoCollector()

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8012, lifespan="off")
