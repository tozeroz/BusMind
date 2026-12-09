"""Tests for the 12.9 AI assistant extensions.

Covers the FAQ knowledge base, deterministic route comparison, the specific
clarification wording, and the capability-boundary answer.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.schemas.ai_travel import AiMode, AiTravelRequest, AiTravelStatus
from app.services.ai_service import AiTravelService
from app.services.ai_service.faq import CAPABILITY_ANSWER, find_faq_entry
from app.services.ai_service.orchestration import RuleBasedTravelOrchestrator
from app.services.ai_service.personalization import build_profile
from app.services.ai_service.service import invalidate_profile_cache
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


@pytest.mark.parametrize(
    "question",
    ["哪条路线最快", "推荐一条路线", "哪条路线不太挤"],
)
@pytest.mark.asyncio
async def test_route_questions_without_stations_ask_for_them(question):
    service = AiTravelService(StaticRecommender([]))

    result = await service.answer(AiTravelRequest(question=question))

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert result.missing_fields == ["start_station_id", "end_station_id"]
    assert "起点" in result.answer and "终点" in result.answer


@pytest.mark.asyncio
async def test_unrelated_question_gets_capability_boundary():
    service = AiTravelService(StaticRecommender([]))

    result = await service.answer(AiTravelRequest(question="帮我写一首关于春天的诗"))

    assert result.status == AiTravelStatus.COMPLETED
    assert result.answer == CAPABILITY_ANSWER
    assert result.missing_fields == []


def _weather_overview(*, rain_mm: float | None = 0.0, temperature: float = 27.0):
    return SimpleNamespace(
        available=True,
        location=SimpleNamespace(area="Yishun", latitude=1.43, longitude=103.83),
        current=SimpleNamespace(
            temperature_c=temperature,
            forecast="Light Rain" if rain_mm else "Partly Cloudy (Day)",
            forecast_zh="小雨" if rain_mm else "局部多云",
        ),
        today=SimpleNamespace(temperature_high_c=32.0, temperature_low_c=25.0),
        rainfall_mm=rain_mm,
        uv=SimpleNamespace(value=7.0, level="High"),
        source="NEA/data.gov.sg",
        observed_at=None,
        stale=False,
    )


def test_orchestrator_marks_weather_questions():
    orchestrator = RuleBasedTravelOrchestrator()

    weather = orchestrator.resolve(AiTravelRequest(question="现在天气怎么样，要带伞吗"), None)
    assert weather.action == "weather"

    route = orchestrator.resolve(
        AiTravelRequest(question="下雨了从 Yishun Int 到 Khatib 怎么走"), None
    )
    assert route.action != "weather"


@pytest.mark.asyncio
async def test_weather_action_answers_from_provider():
    service = AiTravelService(
        StaticRecommender([]),
        weather_provider=lambda: _weather_overview(rain_mm=1.2),
    )

    result = await service.answer(AiTravelRequest(question="现在天气怎么样，要带伞吗"))

    assert result.status == AiTravelStatus.COMPLETED
    assert result.used_tools == ["weather_overview"]
    assert "Yishun" in result.answer
    assert "带伞" in result.answer
    assert "NEA" in result.answer


@pytest.mark.asyncio
async def test_weather_provider_failure_degrades_without_inventing():
    def broken():
        raise RuntimeError("NEA down")

    service = AiTravelService(StaticRecommender([]), weather_provider=broken)

    result = await service.answer(AiTravelRequest(question="现在天气怎么样"))

    assert result.status == AiTravelStatus.DEGRADED
    assert result.fallback is True
    assert "拿不到天气" in result.answer


@pytest.mark.asyncio
async def test_route_answer_carries_weather_in_evidence():
    client = RecordingClient()
    routes = [_route(852, eta=5.8, score=86.9)]
    service = AiTravelService(
        StaticRecommender(routes),
        client=client,
        weather_provider=lambda: _weather_overview(rain_mm=2.0),
    )

    result = await service.answer(
        AiTravelRequest(
            question="从起点站到终点站怎么走",
            start_station_id=1,
            end_station_id=2,
        )
    )

    assert result.status == AiTravelStatus.COMPLETED
    assert "步行段建议带伞" in "；".join(result.reminders)
    payload = client.messages[-1]["content"]
    assert '"weather"' in payload
    assert "rainfall_mm" in payload


def test_build_profile_decays_recent_selections():
    now = datetime(2026, 12, 9, tzinfo=timezone.utc)
    profile = build_profile(
        [
            {
                "selected_route_id": 854,
                "origin_name": "A",
                "destination_name": "B",
                "created_at": now - timedelta(days=1),
            },
            {
                "selected_route_id": 852,
                "origin_name": "A",
                "destination_name": "B",
                "created_at": now - timedelta(days=90),
            },
        ],
        now=now,
    )

    assert profile is not None
    assert profile.line_weights["854"] > profile.line_weights["852"]
    assert profile.line_counts["854"] == 1
    assert profile.od_line_counts[("a", "b", "854")] == 1
    assert profile.sample_size == 2


def _history(route_id: int, *, days_ago: int = 1):
    return {
        "selected_route_id": route_id,
        "origin_name": "起点站",
        "destination_name": "终点站",
        "created_at": datetime.now(timezone.utc) - timedelta(days=days_ago),
    }


@pytest.mark.asyncio
async def test_personalization_boosts_history_line_and_reports_reason():
    invalidate_profile_cache()
    routes = [_route(852, score=86.0), _route(854, score=85.0)]
    service = AiTravelService(
        StaticRecommender(routes),
        client=RecordingClient(),
        history_provider=lambda user_id: [_history(854), _history(854, days_ago=3)],
    )

    result = await service.answer(
        AiTravelRequest(
            question="帮我推荐路线",
            start_station_id=1,
            end_station_id=2,
            user_id=7,
        )
    )

    assert result.recommended_route_id == routes[1].route_id
    assert result.personalization is not None
    assert result.personalization["applied"] is True
    assert result.personalization["profile_version"] == "v1"
    assert result.personalization["reasons"]
    assert "相似起终点" in result.personalization["reasons"][0]


@pytest.mark.asyncio
async def test_personalization_stays_off_for_anonymous_requests():
    invalidate_profile_cache()
    routes = [_route(852, score=86.0), _route(854, score=85.0)]
    calls: list[int] = []

    def provider(user_id: int):
        calls.append(user_id)
        return [_history(854)]

    service = AiTravelService(StaticRecommender(routes), history_provider=provider)

    result = await service.answer(
        AiTravelRequest(question="帮我推荐路线", start_station_id=1, end_station_id=2)
    )

    assert result.personalization is None
    assert calls == []


@pytest.mark.asyncio
async def test_personalization_can_be_disabled_by_the_user():
    invalidate_profile_cache()
    routes = [_route(852, score=86.0), _route(854, score=85.0)]
    calls: list[int] = []

    def provider(user_id: int):
        calls.append(user_id)
        return [_history(854)]

    service = AiTravelService(StaticRecommender(routes), history_provider=provider)

    result = await service.answer(
        AiTravelRequest(
            question="帮我推荐路线",
            start_station_id=1,
            end_station_id=2,
            user_id=11,
            personalization_enabled=False,
        )
    )

    assert result.personalization is None
    assert result.recommended_route_id == routes[0].route_id
    assert calls == []


@pytest.mark.asyncio
async def test_profile_is_cached_for_five_minutes():
    invalidate_profile_cache()
    routes = [_route(852, score=86.0), _route(854, score=85.0)]
    calls: list[int] = []

    def provider(user_id: int):
        calls.append(user_id)
        return [_history(854)]

    service = AiTravelService(StaticRecommender(routes), history_provider=provider)

    for _ in range(2):
        await service.answer(
            AiTravelRequest(
                question="帮我推荐路线",
                start_station_id=1,
                end_station_id=2,
                user_id=11,
            )
        )

    assert calls == [11]


