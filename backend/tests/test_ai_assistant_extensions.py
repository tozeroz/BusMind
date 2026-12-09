"""Tests for the 12.9 AI assistant extensions.

Covers the FAQ knowledge base, deterministic route comparison, the specific
clarification wording, and the capability-boundary answer.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.schemas.ai_travel import AiMode, AiTravelRequest, AiTravelStatus
from app.services.ai_service import AiTravelService
from app.services.ai_service.faq import CAPABILITY_ANSWER, find_faq_entry
from app.services.ai_service.orchestration import RuleBasedTravelOrchestrator
from app.schemas.recommendation import RouteRecommendation


class RecordingClient:
    def __init__(self) -> None:
        self.called = 0
        self.messages = None

    async def chat(self, messages):
        self.called += 1
        self.messages = messages
        return "模型回答"


class StaticRecommender:
    def __init__(self, items: list[RouteRecommendation]) -> None:
        self.items = items
        self.calls = 0

    async def recommend(self, request):
        self.calls += 1
        return SimpleNamespace(items=list(self.items))


def _route(service_no: int, *, eta: float = 5.0, score: float = 80.0) -> RouteRecommendation:
    return RouteRecommendation.model_validate(
        {
            "route_id": f"graph_({service_no},)_1_2",
            "line_ids": [service_no],
            "segments": [
                {
                    "segment_order": 1,
                    "line_id": service_no,
                    "line_name": f"Bus {service_no}",
                    "boarding_station_id": 1,
                    "alighting_station_id": 2,
                    "ride_time_minutes": 8.0,
                }
            ],
            "boarding_station": {
                "station_id": 1,
                "station_name": "起点站",
                "longitude": 103.8,
                "latitude": 1.4,
            },
            "alighting_station": {
                "station_id": 2,
                "station_name": "终点站",
                "longitude": 103.9,
                "latitude": 1.5,
            },
            "predicted_eta_minutes": eta,
            "predicted_load": {
                "predicted_load_level": "seats_available",
                "predicted_load_rate": 0.35,
                "load_score": 90,
            },
            "walk_time_minutes": 4.0,
            "ride_time_minutes": 8.0,
            "total_time_minutes": 8.0 + eta + 4.0,
            "transfer_count": 0,
            "experience_score": score,
            "recommend_types": [],
            "reason": f"Bus {service_no} 测试路线",
        }
    )


def test_faq_entry_matches_fare_and_payment():
    assert find_faq_entry("新加坡公交票价怎么算").key == "fare"
    assert find_faq_entry("可以用银行卡刷卡吗").key == "payment"
    assert find_faq_entry("东西落在车上了怎么办").key == "lost_found"
    assert find_faq_entry("车几点收班").key == "operating_hours"


def test_orchestrator_marks_faq_without_stealing_route_requests():
    orchestrator = RuleBasedTravelOrchestrator()

    faq = orchestrator.resolve(AiTravelRequest(question="新加坡公交票价怎么算"), None)
    assert faq.action == "faq"
    assert faq.mode == AiMode.QA

    route = orchestrator.resolve(
        AiTravelRequest(
            question="从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走，票价大概多少"
        ),
        None,
    )
    assert route.action != "faq"


def test_orchestrator_only_marks_explicit_comparisons():
    orchestrator = RuleBasedTravelOrchestrator()

    compare = orchestrator.resolve(
        AiTravelRequest(question="比较 Bus 852 和 Bus 854 哪个更舒适"), None
    )
    assert compare.action == "compare"

    adverb = orchestrator.resolve(AiTravelRequest(question="哪条路线比较舒适？"), None)
    assert adverb.action != "compare"


@pytest.mark.asyncio
async def test_faq_answer_is_deterministic_and_skips_model():
    client = RecordingClient()
    service = AiTravelService(StaticRecommender([]), client=client)

    result = await service.answer(AiTravelRequest(question="新加坡公交票价怎么算"))

    assert result.status == AiTravelStatus.COMPLETED
    assert result.used_tools == ["faq_knowledge_base"]
    assert "里程" in result.answer or "计费" in result.answer
    assert "来源" in result.answer
    assert "有效期" in result.answer
    assert client.called == 0


@pytest.mark.asyncio
async def test_compare_returns_table_and_skips_model():
    client = RecordingClient()
    routes = [_route(852, eta=5.8, score=86.9), _route(854, eta=0.8, score=82.0)]
    service = AiTravelService(StaticRecommender(routes), client=client)

    result = await service.answer(
        AiTravelRequest(
            question="比较 Bus 852 和 Bus 854 哪个更舒适",
            start_station_id=1,
            end_station_id=2,
        )
    )

    assert result.status == AiTravelStatus.COMPLETED
    assert "| 线路 |" in result.answer
    assert "Bus 852" in result.answer and "Bus 854" in result.answer
    assert "体验分" in result.answer
    assert result.used_tools[-1] == "route_comparison"
    assert result.recommended_route_id is None
    assert client.called == 0


@pytest.mark.asyncio
async def test_compare_without_stations_asks_for_them():
    service = AiTravelService(StaticRecommender([]))

    result = await service.answer(AiTravelRequest(question="比较 Bus 852 和 Bus 854"))

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert "还差起点和终点" in result.answer


@pytest.mark.asyncio
async def test_missing_end_station_gets_specific_answer():
    service = AiTravelService(StaticRecommender([]))

    result = await service.answer(
        AiTravelRequest(question="帮我查一下路线", start_station_id=1)
    )

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert "还差终点" in result.answer
    assert "站码" in result.answer


@pytest.mark.asyncio
async def test_context_free_realtime_question_asks_for_station():
    service = AiTravelService(StaticRecommender([]))

    result = await service.answer(AiTravelRequest(question="下一班车多久到"))

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert "哪个站" in result.answer


@pytest.mark.asyncio
async def test_unrelated_question_gets_capability_boundary():
    service = AiTravelService(StaticRecommender([]))

    result = await service.answer(AiTravelRequest(question="帮我写一首关于春天的诗"))

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert result.answer == CAPABILITY_ANSWER
