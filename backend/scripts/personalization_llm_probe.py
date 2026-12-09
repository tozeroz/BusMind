"""One bounded, read-only transit query against the configured model provider."""
import asyncio
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'),str(ROOT)]

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.api.v1.dependencies import get_recommendation_service
from app.models.user import User
from app.services.intelligence_gateway_mysql import MySQLTransitGateway
from app.services.personalization_service import PersonalizedRecommendationService
from app.services.ai_service import AiTravelService
from app.services.ai_service.orchestration import ConversationStore
from app.schemas.ai_travel import AiTravelRequest


async def main():
    logging.disable(logging.CRITICAL)  # Do not export raw provider error bodies.
    test_path = ROOT / '.tmp' / 'personalization-review.sqlite3'
    test_engine = create_engine(f'sqlite:///{test_path.as_posix()}')
    with Session(test_engine) as user_db, SessionLocal() as transit_db:
        user = user_db.query(User).filter_by(username='personalization_review_b').one()
        base = get_recommendation_service(MySQLTransitGateway(transit_db))
        service = AiTravelService(PersonalizedRecommendationService(base,user_db,user.user_id,explicit=False),store=ConversationStore())
        report = {'sampled_at':datetime.now().astimezone().isoformat(), 'provider_configured':service.client is not None,
            'environment':'existing transit MySQL read only; isolated review user; configured model provider'}
        if service.client is not None:
            result = await service.answer(AiTravelRequest(question='从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走，请结合我的偏好解释'))
            chosen = result.related_routes[0] if result.related_routes else None
            names = [s.line_name for s in chosen.segments] if chosen else []
            report.update({'status':result.status.value,'fallback':result.fallback,'answer':result.answer,
                'recommended_route_id':result.recommended_route_id,'line_names':names,
                'personalization':chosen.personalization if chosen else {},
                'checks':{'route_id_consistent': bool(chosen and chosen.route_id == result.recommended_route_id),
                    'mentions_chosen_line':bool(names and all(name in result.answer for name in names)),
                    'mentions_profile_evidence':any(word in result.answer for word in ('历史','偏好','选择过','选择了'))}})
            report['online_verified'] = result.status.value == 'completed' and all(report['checks'].values())
        else:
            report.update({'online_verified':False,'reason':'provider not configured; local fallback already verified separately'})
    output = ROOT / 'docs/答辩前测试与修复/evidence/personalization-llm.json'
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__ == '__main__':
    asyncio.run(main())
