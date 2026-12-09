"""Isolated SQLite accounts + real HTTP handlers; no production writes."""
import asyncio
import json
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.ai.router import router as ai_router
from app.api.v1.recommend.router import router as recommend_router
from app.api.v1.user.user_api import router as user_router
from app.api.v1.dependencies import get_ai_service, get_recommendation_service
from app.core.time_utils import utc_now_naive
from app.dependencies.auth import get_db, create_access_token
from app.models.user import User, QueryHistory
from app.schemas.recommendation import RecommendRoutesRequest, RecommendRoutesResult, Preference
from app.schemas.personalization import PreferenceSettings
from app.services.ai_service import AiTravelService
from app.services.ai_service.orchestration import ConversationStore
from app.services.intelligence_gateway import DemoIntelligenceGateway
from app.services.personalization_service import (
    PersonalizedRecommendationService, profile, record_selection, save_settings, clear_selections,
)
from backend.tests.test_ai_service import _make_route


class Routes:
    gateway = DemoIntelligenceGateway()

    def __init__(self):
        self.items = [_make_route(1, score=82), _make_route(2, score=80), _make_route(3, score=60)]
        self.items[0].total_time_minutes = 25
        self.items[1].total_time_minutes = 20
        self.items[2].total_time_minutes = 15
        self.items[1].walk_time_minutes = 2

    async def recommend(self, request):
        items = list(self.items)
        items = [r for r in items if r.transfer_count <= request.max_transfer_count and
            (request.max_walk_minutes is None or r.walk_time_minutes <= request.max_walk_minutes)]
        if request.preference == Preference.FASTEST:
            items.sort(key=lambda r: r.total_time_minutes)
        elif request.preference == Preference.LESS_WALKING:
            items.sort(key=lambda r: r.walk_time_minutes)
        return RecommendRoutesResult(items=items, preference=request.preference, generated_at=utc_now_naive(),
            **{key+'_route_id': self.items[0].route_id for key in ('best_experience','fastest','least_crowded','least_walking','least_transfer')})


@pytest.fixture
def db():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    User.__table__.create(engine)
    QueryHistory.__table__.create(engine)
    with Session(engine, expire_on_commit=False) as session:
        session.add_all([User(user_id=i, username=f'person{i}', password_hash='unused', status='active') for i in (1,2)])
        session.commit()
        yield session
    engine.dispose()


def request(**kwargs):
    return RecommendRoutesRequest(start_station_id=1, end_station_id=2, **kwargs)


def rec(db, uid=1, **kwargs):
    return asyncio.run(PersonalizedRecommendationService(Routes(), db, uid).recommend(request(**kwargs)))


def test_cold_start_anonymous_off_and_query_not_selection(db):
    base = Routes()
    anonymous = asyncio.run(PersonalizedRecommendationService(base, db, None).recommend(request()))
    cold = rec(db)
    assert [r.route_id for r in cold.items] == [r.route_id for r in anonymous.items]
    assert not cold.personalization['applied']
    assert profile(db,1)['sample_count'] == 0
    db.add(QueryHistory(user_id=1, query_type='route_search', selected_route_id=2))
    db.commit()
    assert profile(db,1)['sample_count'] == 0
    save_settings(db,1,PreferenceSettings(enabled=False, preference='fastest'))
    assert rec(db).items[0].route_id == base.items[0].route_id
    assert rec(db, preference='fastest').items[0].route_id == base.items[2].route_id


def test_history_bonus_bounds_quality_and_cache_immutability(db):
    base = Routes()
    for _ in range(10):
        offer = rec(db)
        record_selection(db,1,next(r for r in offer.items if r.route_id == 'route_2').selection_token)
        record_selection(db,1,next(r for r in offer.items if r.route_id == 'route_3').selection_token)
    # These selections have conflicting physical optima; no invented profile.
    result = asyncio.run(PersonalizedRecommendationService(base, db,1).recommend(request(preference='balanced')))
    assert result.items[0].route_id == 'route_2'
    assert max(r.personalization['history_bonus'] for r in result.items) <= 8
    bad = next(r for r in result.items if r.route_id == 'route_3')
    assert bad.personalization['history_bonus'] == 0
    assert base.items[0].personalization == {} and base.items[0].selection_token is None
    assert result.items[0].experience_score == 80
    disabled = save_settings(db,1,PreferenceSettings(enabled=False))
    assert disabled['source'] == 'disabled'
    assert rec(db).items[0].route_id == 'route_1'


def test_profile_saved_explicit_clear_and_idempotency(db):
    for _ in range(3):
        offer = rec(db)
        token = next(r for r in offer.items if r.route_id == 'route_3').selection_token
        assert record_selection(db,1,token)['recorded']
        assert not record_selection(db,1,token)['recorded']
    assert profile(db,1)['inferred_preference'] == 'fastest'
    assert rec(db).preference == 'fastest'
    assert rec(db).items[0].route_id != 'route_3', 'inferred preference must also obey the total history influence cap'
    assert profile(db,2)['sample_count'] == 0
    with pytest.raises(ValueError):
        record_selection(db,2,token)
    with pytest.raises(ValueError):
        record_selection(db,1,token+'x')
    save_settings(db,1,PreferenceSettings(preference='less_walking'))
    assert rec(db).preference == 'less_walking'
    assert rec(db, preference='balanced').preference == 'balanced'
    assert profile(db,2)['settings']['preference'] is None
    save_settings(db,1,PreferenceSettings())
    assert rec(db).preference == 'fastest'
    clear_selections(db,1)
    assert profile(db,1)['source'] == 'default'


def test_old_history_expires_and_hard_constraints(db):
    token = rec(db).items[1].selection_token
    record_selection(db,1,token)
    row = db.query(QueryHistory).filter_by(query_type='route_selection').one()
    row.created_at = utc_now_naive() - timedelta(days=31)
    db.commit()
    assert profile(db,1)['sample_count'] == 0
    assert all(r.walk_time_minutes <= 2 for r in rec(db,max_walk_minutes=2).items)


def test_profile_failure_preserves_base_and_clear_preserves_favorites(db, monkeypatch):
    import app.services.personalization_service as module
    db.add(QueryHistory(user_id=1,query_type='__favorite__',selected_route_id=1,query_content='line'))
    db.add(QueryHistory(user_id=1,query_type='route_search'))
    db.commit()
    save_settings(db,1,PreferenceSettings(preference='comfort'))
    record_selection(db,1,rec(db).items[0].selection_token)
    clear_selections(db,1)
    assert db.query(QueryHistory).filter_by(query_type='__favorite__').count() == 1
    assert db.query(QueryHistory).filter_by(query_type='route_search').count() == 1
    assert profile(db,1)['settings']['preference'] == 'comfort'
    monkeypatch.setattr(module,'profile',lambda *args: (_ for _ in ()).throw(RuntimeError('test unavailable')))
    assert rec(db).items[0].route_id == Routes().items[0].route_id
    assert not rec(db).personalization['applied']


def test_explicit_priority_eta_gate_and_preference_change_with_old_context(db):
    for _ in range(5):
        record_selection(db,1,next(r for r in rec(db).items if r.route_id == 'route_1').selection_token)
    assert rec(db,preference='fastest').items[0].route_id == 'route_3'
    base = Routes()
    base.items[0].predicted_eta_minutes = 21
    result = asyncio.run(PersonalizedRecommendationService(base,db,1).recommend(request(preference='balanced')))
    route = next(r for r in result.items if r.route_id == 'route_1')
    assert route.personalization['history_bonus'] == 0


def test_ai_generic_recommend_reloads_profile_over_old_page_context(http):
    original = http.post('/api/v1/recommend-routes',headers=auth(1),json={'start_station_id':1,'end_station_id':2}).json()['data']
    http.put('/api/v1/users/me/preferences',headers=auth(1),json={'enabled':True,'preference':'fastest'})
    result = http.post('/api/v1/ai/travel',headers=auth(1),json={'question':'按我的偏好推荐路线',
        'start_station_id':1,'end_station_id':2,'context':{'items':original['items']}}).json()['data']
    assert result['resolved_slots']['preference'] == 'fastest'
    assert result['recommended_route_id'] == 'route_3'


@pytest.fixture
def http(db):
    app = FastAPI()
    app.include_router(user_router,prefix='/api/v1')
    app.include_router(recommend_router,prefix='/api/v1')
    app.include_router(ai_router,prefix='/api/v1')
    routes = Routes()
    ai = AiTravelService(routes,store=ConversationStore())
    ai.client = None
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_recommendation_service] = lambda: routes
    app.dependency_overrides[get_ai_service] = lambda: ai
    with TestClient(app) as client:
        yield client


def auth(uid):
    return {'Authorization': 'Bearer '+create_access_token({'sub': f'person{uid}'})}


def test_http_identity_persistence_history_ai_and_invalid_auth(http,db):
    assert http.get('/api/v1/users/me/preferences').status_code == 401
    assert http.post('/api/v1/recommend-routes', json=request().model_dump(mode='json'),headers={'Authorization':'Bearer bad'}).status_code == 401
    saved = http.put('/api/v1/users/me/preferences',headers=auth(1),json={'enabled':True,'preference':'fastest'})
    assert saved.status_code == 200
    assert http.get('/api/v1/users/me/preferences',headers=auth(1)).json()['data']['source'] == 'saved'
    assert http.get('/api/v1/users/me/preferences',headers=auth(2)).json()['data']['source'] == 'default'
    result = http.post('/api/v1/recommend-routes',headers=auth(1),json={'start_station_id':1,'end_station_id':2}).json()['data']
    assert result['preference'] == 'fastest'
    token = result['items'][0]['selection_token']
    db.add(User(user_id=3,username='1',password_hash='unused',status='active'))
    db.commit()
    assert http.get('/api/v1/users/me/preferences',headers={'Authorization':'Bearer '+token}).status_code == 401, 'selection token must never authenticate a numeric username'
    assert http.post('/api/v1/users/me/route-selections',headers=auth(2),json={'selection_token':token}).status_code == 400
    assert http.post('/api/v1/users/me/route-selections',headers=auth(1),json={'selection_token':token}).status_code == 200
    history = http.get('/api/v1/users/me/query-history',headers=auth(1)).json()['data']
    assert history['total'] == 1
    assert json.loads(history['histories'][0]['query_content'])['route_id'] == result['recommended_route_id']
    assert http.get('/api/v1/users/me/query-history',headers=auth(2)).json()['data']['total'] == 0
    first = http.post('/api/v1/ai/travel',headers=auth(1),json={'question':'从站点1到站点2怎么走'}).json()['data']
    assert first['resolved_slots']['preference'] == 'fastest'
    assert first['recommended_route_id'] == first['related_routes'][0]['route_id']
    assert '保存的最快' in first['answer']
    explain = http.post('/api/v1/ai/travel',headers=auth(1),json={'question':'为什么推荐','conversation_id':first['conversation_id']}).json()['data']
    assert explain['recommended_route_id'] == first['recommended_route_id']
    stolen = http.post('/api/v1/ai/travel',headers=auth(2),json={'question':'为什么推荐','conversation_id':first['conversation_id']}).json()['data']
    assert stolen['status'] == 'needs_clarification'
    assert stolen['related_routes'] == []


def test_http_new_domain_conversation_and_history_isolation(http, db):
    a=http.post('/api/v1/ai/travel',headers=auth(1),json={'question':'下一班多久到？'}).json()['data']
    assert a['domain']=='arrival' and a['missing_fields']==['arrival_stop']
    b=http.post('/api/v1/ai/travel',headers=auth(2),json={'question':'现金找零吗','conversation_id':a['conversation_id']}).json()['data']
    assert b['domain']=='transit_faq' and b['conversation_id']!=a['conversation_id']
    assert b['answer_source']=='official_faq' and b['related_routes']==[]
    again=http.post('/api/v1/ai/travel',headers=auth(1),json={'question':'下一班多久到？','conversation_id':a['conversation_id']}).json()['data']
    assert again['conversation_id']==a['conversation_id'] and again['missing_fields']==['arrival_stop']
    for user_id in (1,2):
        history=http.get('/api/v1/users/me/query-history',headers=auth(user_id)).json()['data']
        assert history['total']==0, 'FAQ/arrival questions must not write route selections'
