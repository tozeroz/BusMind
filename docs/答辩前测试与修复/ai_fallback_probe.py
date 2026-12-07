"""离线验证 AI 降级路径与关联路线一致性：不访问网络/数据库，不消耗模型额度。"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.schemas.ai_travel import AiTravelRequest
from app.schemas.recommendation import RouteRecommendation
from app.services.ai_service.service import AiTravelService
from app.services.ai_service.orchestration import ConversationStore
from llm.providers.deepseek import DeepSeekError

routes = [
    RouteRecommendation.model_validate(item)
    for item in json.loads(
        (HERE / "evidence/recommendation-comfort.json").read_text(encoding="utf-8")
    )["items"]
]


class FailingClient:
    async def chat(self, messages, response_format=None):
        raise DeepSeekError("模拟 DeepSeek 超时")


class FakeRecommender:
    def __init__(self, items: list[RouteRecommendation]) -> None:
        self.items = items
        self.calls = 0

    async def recommend(self, request):
        self.calls += 1
        return SimpleNamespace(items=list(self.items))


async def main() -> None:
    recommender = FakeRecommender(routes)
    service = AiTravelService(recommender, client=FailingClient(), store=ConversationStore())

    first = await service.answer(AiTravelRequest(
        question="从站点59009到59049怎么走，想舒适一点"))
    rows = [{
        "name": "suggest_with_failing_client",
        "status": first.status.value,
        "mode": first.mode.value,
        "fallback": first.fallback,
        "used_tools": first.used_tools,
        "route_count": len(first.related_routes),
        "route_ids": [r.route_id for r in first.related_routes],
        "answer": first.answer,
        "reminders": first.reminders,
        "recommender_calls": recommender.calls,
        "top_route_id": routes[0].route_id,
        "best_experience_id": max(routes, key=lambda r: r.experience_score).route_id,
    }]

    # 未配置 Key 的等价路径：绕过构造期读取环境变量
    service.client = None
    no_key = await service.answer(AiTravelRequest(
        question="从站点59009到59049怎么走，想舒适一点"))
    rows.append({
        "name": "suggest_without_client",
        "status": no_key.status.value,
        "mode": no_key.mode.value,
        "fallback": no_key.fallback,
        "used_tools": no_key.used_tools,
        "route_count": len(no_key.related_routes),
        "route_ids": [r.route_id for r in no_key.related_routes],
        "answer": no_key.answer,
        "reminders": no_key.reminders,
        "top_route_id": routes[0].route_id,
        "best_experience_id": max(routes, key=lambda r: r.experience_score).route_id,
    })

    # 无路线证据的 qa/explain 追问
    qa = await service.answer(AiTravelRequest(mode="qa", question="下一班车多久到？"))
    explain = await service.answer(AiTravelRequest(mode="explain", question="为什么推荐这条？"))
    rows.append({"name": "qa_without_evidence", "status": qa.status.value,
                 "mode": qa.mode.value, "missing_fields": qa.missing_fields,
                 "fallback": qa.fallback, "route_count": len(qa.related_routes)})
    rows.append({"name": "explain_without_evidence", "status": explain.status.value,
                 "mode": explain.mode.value, "missing_fields": explain.missing_fields,
                 "fallback": explain.fallback, "route_count": len(explain.related_routes)})

    # 有效上下文但客户端失败：解释路径是否降级且保留路线
    context = {"items": [routes[0].model_dump(mode="json")]}
    explained = await service.answer(AiTravelRequest(
        mode="explain", question="为什么推荐这条路线？",
        route_id=routes[0].route_id, context=context))
    rows.append({"name": "explain_with_failing_client", "status": explained.status.value,
                 "mode": explained.mode.value, "fallback": explained.fallback,
                 "used_tools": explained.used_tools,
                 "route_count": len(explained.related_routes),
                 "answer": explained.answer, "reminders": explained.reminders})

    print(json.dumps(rows, ensure_ascii=False, indent=2))
    (HERE / "evidence/ai-fallback.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


asyncio.run(main())
