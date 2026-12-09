"""Local verification server: isolated accounts/history, existing transit DB read only.

Run from repository root: .venv/Scripts/python backend/scripts/personalization_review_server.py
No startup collectors or migrations. Never use this test harness for deployment.
"""
import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]

import uvicorn
from fastapi import Request, Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.dependencies.auth import get_db, get_password_hash
from app.db.session import SessionLocal
from app.models.user import User, QueryHistory
from app.api.v1.dependencies import get_ai_service, get_recommendation_service
from app.services.ai_service import AiTravelService
from app.api.v1.user import user_api

test_path = ROOT / '.tmp' / 'personalization-review.sqlite3'
test_path.parent.mkdir(exist_ok=True)
test_engine = create_engine(f'sqlite:///{test_path.as_posix()}', connect_args={'check_same_thread':False})
User.__table__.create(test_engine,checkfirst=True)
QueryHistory.__table__.create(test_engine,checkfirst=True)
ReviewSession = sessionmaker(bind=test_engine,expire_on_commit=False)
with ReviewSession() as db:
    for suffix in ('a','b'):
        username = f'personalization_review_{suffix}'
        if not db.query(User).filter_by(username=username).first():
            review_password = os.environ.get('BUSMIND_REVIEW_PASSWORD')
            if not review_password:
                raise RuntimeError('Set BUSMIND_REVIEW_PASSWORD before creating isolated review accounts')
            db.add(User(username=username,password_hash=get_password_hash(review_password),nickname=f'偏好验收 {suffix.upper()}',role='passenger',status='active'))
    db.commit()


def verification_db(request: Request):
    # Transit endpoints continue reading the existing dataset. Only user data is
    # redirected to the disposable database; the recommendation gateway has its
    # own dependency and reads the existing transit database as usual.
    isolated = request.url.path.startswith(('/api/v1/users','/api/v1/ai','/api/v1/recommend-routes'))
    with (ReviewSession() if isolated else SessionLocal()) as db:
        yield db


def review_ai(recommendation_service=Depends(get_recommendation_service)):
    service = AiTravelService(recommendation_service)
    service.client = None
    return service


class NoCollector:
    def trigger_once(self, **kwargs):
        return 'disabled_for_isolated_review'


app.dependency_overrides[get_db] = verification_db
app.dependency_overrides[get_ai_service] = review_ai
user_api.get_default_scheduler = lambda: NoCollector()

if __name__ == '__main__':
    uvicorn.run(app,host='127.0.0.1',port=8012,lifespan='off')
