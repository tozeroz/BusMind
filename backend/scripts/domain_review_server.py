"""Domain acceptance: isolated user DB, read-only transit DB, no collectors.

External model is disabled by default. The opt-in gate permits exactly one
approved general question, never a route/profile request. It is test-only.
"""
import os
import json
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
from fastapi import Depends
from personalization_review_server import app
from app.api.v1.dependencies import get_ai_service, get_recommendation_service
from app.services.ai_service import AiTravelService
from app.services.ai_service.domains import GENERAL_PROMPT, general_guard_reason
from llm.providers.deepseek import DeepSeekError
import uvicorn

APPROVED_QUESTION = '通勤前怎样整理随身物品？'

class OneApprovedQuestionClient:
    def __init__(self):
        self.client = AiTravelService._build_default_client()
        self.remaining = 1

    async def chat(self, messages):
        expected = [{'role':'system','content':GENERAL_PROMPT}, {'role':'user','content':APPROVED_QUESTION}]
        if messages != expected or self.remaining <= 0 or self.client is None:
            raise DeepSeekError('External model disabled in isolated review')
        if urlparse(self.client.config.base_url).hostname != 'api.deepseek.com':
            raise DeepSeekError('Model destination differs from approved hostname')
        self.remaining -= 1
        reply = await self.client.chat(messages)
        reason = general_guard_reason(reply)
        # This fixture sends only an approved synthetic question. Preserve the
        # public response for offline reproduction; never persist secret/prompt
        # patterns, provider error bodies, credentials or account information.
        record = {'captured_at':datetime.now(timezone.utc).isoformat(), 'approved_calls_used':1, 'remaining_calls':self.remaining, 'question':APPROVED_QUESTION, 'destination':'api.deepseek.com',
                  'message_count':2, 'contains_account_history_routes_location':False,
                  'source':'real approved model response; not official business evidence',
                  'guard_reason':reason,
                  'reply':reply if reason not in ('secret_pattern','internal_prompt') else '[withheld]'}
        output = Path(__file__).resolve().parents[2] / '.tmp' / 'domain-approved-model-response.json'
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        return reply

class LocalModelStubClient:
    """Only a labeled UI fixture; never calls an external provider."""
    async def chat(self, messages):
        expected = [{'role':'system','content':GENERAL_PROMPT}, {'role':'user','content':'如何整理出门物品？'}]
        if messages != expected:
            raise DeepSeekError('Question outside local UI fixture')
        return '出门前检查钥匙、交通卡和水杯，按清单分类放入随身包，再确认手机电量。'

class LocalModelStubService(AiTravelService):
    async def answer(self, request):
        result = await super().answer(request)
        if result.domain == 'general' and result.answer_source == 'model':
            result.reminders.append('隔离页面验收：本次是本地模型模拟响应，未调用外部模型。')
            result.payload['verification_mode'] = 'local_model_stub'
        return result

if os.getenv('BUSMIND_REVIEW_LOCAL_MODEL_STUB') == '1':
    if os.getenv('BUSMIND_REVIEW_APPROVED_GENERAL') == '1':
        raise RuntimeError('Local mock and external model gates must not be enabled together')
    def local_stub_review_ai(recommendation_service=Depends(get_recommendation_service)):
        return LocalModelStubService(recommendation_service, client=LocalModelStubClient())
    app.dependency_overrides[get_ai_service] = local_stub_review_ai
elif os.getenv('BUSMIND_REVIEW_APPROVED_GENERAL') == '1':
    approved_client = OneApprovedQuestionClient()
    def approved_review_ai(recommendation_service=Depends(get_recommendation_service)):
        return AiTravelService(recommendation_service, client=approved_client)
    app.dependency_overrides[get_ai_service] = approved_review_ai

if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=8013, lifespan='off')
