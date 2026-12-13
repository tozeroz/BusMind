from types import SimpleNamespace

import pytest

from app.core.intelligence_exceptions import BusinessError
from app.schemas.ai_travel import AiMode, AiTravelRequest, AiTravelStatus
from app.schemas.recommendation import (
    Preference,
    RecommendRoutesRequest,
    RouteRecommendation,
)
from app.services.ai_service import AiTravelService
from app.services.ai_service import service as ai_service_module
from app.services.ai_service.orchestration import (
    ConversationStore,
    RuleBasedTravelOrchestrator,
    _extract_preference,
    _extract_station_id,
)
from app.services.ai_service.service import _limit_evidence_routes
from app.services.eta_service import EtaService
from app.services.intelligence_gateway import DemoIntelligenceGateway
from app.services.load_service import PassengerLoadService
from app.services.recommend_service import (
    RecommendationService,
    TravelExperienceService,
)
from llm.providers.deepseek import DeepSeekClient, DeepSeekError


class FakeDeepSeekClient:
    def __init__(self) -> None:
        self.messages = None

    async def chat(self, messages):
        self.messages = messages
        return "建议选择体验分更高的路线，车内更宽敞"


class FailingDeepSeekClient:
    async def chat(self, messages):
        raise DeepSeekError("测试连接失败")


class StaticRecommender:
    def __init__(self, items: list[RouteRecommendation]) -> None:
        self.items = items
        self.calls = 0

    async def recommend(self, request):
        self.calls += 1
        return SimpleNamespace(items=list(self.items))


@pytest.mark.asyncio
async def test_compare_and_recommend_with_reason_retains_candidate_pool():
    routes = [_make_route(index) for index in (1, 2, 3)]
    client = FakeDeepSeekClient()
    service = AiTravelService(StaticRecommender(routes), client=client, store=ConversationStore())
    result = await service.answer(AiTravelRequest(
        question="请比较当前候选路线，推荐一条舒适、少换乘的路线，并说明原因。",
        start_station_id=1, end_station_id=2,
        context={"items": [route.model_dump(mode="json") for route in routes]},
    ))
    assert result.mode == AiMode.SUGGEST
    assert len(result.related_routes) == 3
    assert all(f'"route_id":"{route.route_id}"' in client.messages[1]["content"] for route in routes)
    assert RuleBasedTravelOrchestrator().resolve(AiTravelRequest(question="为什么推荐这条？"), None).mode == AiMode.EXPLAIN


class FailingRecommender:
    async def recommend(self, request):
        raise BusinessError(40400, "no route recommendation found", 404)


def _make_route(
    index: int,
    *,
    eta: float = 5.0,
    score: float = 80.0,
) -> RouteRecommendation:
    return RouteRecommendation.model_validate(
        {
            "route_id": f"route_{index}",
            "line_ids": [index],
            "segments": [
                {
                    "segment_order": 1,
                    "line_id": index,
                    "line_name": f"Bus {index}",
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
            "reason": f"Bus {index} 测试路线",
        }
    )


def _recommendation_service() -> RecommendationService:
    gateway = DemoIntelligenceGateway()
    return RecommendationService(
        gateway,
        EtaService(gateway),
        PassengerLoadService(gateway),
        TravelExperienceService(),
    )


@pytest.mark.asyncio
async def test_ai_service_uses_deepseek_when_available():
    fake_client = FakeDeepSeekClient()
    service = AiTravelService(_recommendation_service(), client=fake_client)
    result = await service.answer(
        AiTravelRequest(
            mode=AiMode.SUGGEST,
            start_station_id=1,
            end_station_id=12,
            question="怎么走？",
        )
    )

    assert result.fallback is False
    assert "体验" in result.answer
    assert "deepseek" in result.used_tools
    assert result.related_routes
    assert result.related_routes[0].segments[0].line_name.startswith("校园")
    assert "怎么走？" in fake_client.messages[1]["content"]
    assert "校园" in fake_client.messages[1]["content"]
    assert '"contract_version":"1.0"' in fake_client.messages[1]["content"]
    assert '"source":"recommendation_service"' in fake_client.messages[1]["content"]
    assert '"model_must_not_invent_realtime_data":true' in fake_client.messages[1]["content"]


@pytest.mark.asyncio
async def test_ai_service_reports_provider_failure_and_falls_back():
    service = AiTravelService(
        _recommendation_service(),
        client=FailingDeepSeekClient(),
    )
    result = await service.answer(
        AiTravelRequest(
            mode=AiMode.SUGGEST,
            start_station_id=1,
            end_station_id=12,
        )
    )

    assert result.fallback is True
    assert result.status == AiTravelStatus.DEGRADED
    assert "建议选择" in result.answer
    assert result.related_routes
    assert result.recommended_route_id == result.related_routes[0].route_id
    assert result.related_routes[0].segments[0].line_name in result.answer
    assert result.reminders[-1] == "AI 服务暂不可用，已使用本地结果"
    assert all(
        "DeepSeek" not in item and "401" not in item and "http" not in item.lower()
        for item in result.reminders
    )


@pytest.mark.asyncio
async def test_ai_service_does_not_call_model_without_qa_evidence():
    fake_client = FakeDeepSeekClient()
    service = AiTravelService(_recommendation_service(), client=fake_client)

    result = await service.answer(
        AiTravelRequest(mode=AiMode.QA, question="下一班车多久到？")
    )

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert result.missing_fields == ["arrival_stop"]
    assert result.domain == "arrival"
    assert "站" in result.answer
    assert result.fallback is False
    assert fake_client.messages is None


@pytest.mark.asyncio
async def test_ai_service_reports_unknown_explain_route_without_calling_model():
    recommendation_service = _recommendation_service()
    recommendation = await recommendation_service.recommend(
        RecommendRoutesRequest(start_station_id=1, end_station_id=12)
    )
    fake_client = FakeDeepSeekClient()
    service = AiTravelService(recommendation_service, client=fake_client)

    result = await service.answer(
        AiTravelRequest(
            mode=AiMode.EXPLAIN,
            question="为什么推荐这条路线？",
            route_id="route-does-not-exist",
            context={
                "items": [item.model_dump(mode="json") for item in recommendation.items]
            },
        )
    )

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert result.missing_fields == ["route_id"]
    assert result.related_routes
    assert fake_client.messages is None


@pytest.mark.asyncio
async def test_ai_service_explains_only_the_selected_context_route():
    recommendation_service = _recommendation_service()
    recommendation = await recommendation_service.recommend(
        RecommendRoutesRequest(start_station_id=1, end_station_id=12)
    )
    selected = recommendation.items[-1]
    fake_client = FakeDeepSeekClient()
    service = AiTravelService(recommendation_service, client=fake_client)

    result = await service.answer(
        AiTravelRequest(
            mode=AiMode.EXPLAIN,
            question="为什么推荐这条路线？",
            route_id=selected.route_id,
            context={
                "data": {
                    "items": [
                        item.model_dump(mode="json") for item in recommendation.items
                    ]
                }
            },
        )
    )

    assert result.status == AiTravelStatus.COMPLETED
    assert result.fallback is False
    assert result.used_tools == ["provided_route_context", "deepseek"]
    assert [route.route_id for route in result.related_routes] == [selected.route_id]
    assert result.recommended_route_id == selected.route_id
    assert '"source":"request_context"' in fake_client.messages[1]["content"]
    assert f'"route_id":"{selected.route_id}"' in fake_client.messages[1]["content"]


def test_ai_request_normalizes_legacy_low_load_preference():
    request = AiTravelRequest(
        mode=AiMode.SUGGEST,
        question="想坐不太挤的车",
        start_station_id=1,
        end_station_id=12,
        preference="low_load",
    )

    assert request.preference == Preference.COMFORT


@pytest.mark.asyncio
async def test_ai_service_completes_recommend_explain_alternative_conversation():
    recommendation_service = _recommendation_service()
    original_recommend = recommendation_service.recommend
    calls = 0

    async def counted_recommend(request):
        nonlocal calls
        calls += 1
        # Keep a daytime fixture with eligible alternatives; the real clock
        # can select peak-hour demo loads where every other score is >8 lower.
        from datetime import datetime
        request = request.model_copy(update={"depart_time": datetime.fromisoformat("2026-12-09T12:00:00+08:00")})
        return await original_recommend(request)

    recommendation_service.recommend = counted_recommend
    service = AiTravelService(
        recommendation_service,
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    first = await service.answer(
        AiTravelRequest(question="从站点1到站点12怎么走，想舒适一点")
    )
    assert first.mode == AiMode.SUGGEST
    assert first.resolved_slots["start_station_id"] == 1
    assert first.resolved_slots["end_station_id"] == 12
    assert first.resolved_slots["preference"] == "comfort"
    assert len(first.related_routes) > 1
    first_route_id = first.related_routes[0].route_id

    explained = await service.answer(
        AiTravelRequest(
            question="为什么推荐这条？",
            conversation_id=first.conversation_id,
        )
    )
    assert explained.mode == AiMode.EXPLAIN
    assert explained.related_routes[0].route_id == first_route_id
    assert explained.used_tools == ["conversation_snapshot", "deepseek"]

    alternative = await service.answer(
        AiTravelRequest(
            question="换一条",
            conversation_id=first.conversation_id,
        )
    )
    assert alternative.mode == AiMode.SUGGEST
    assert alternative.related_routes[0].route_id != first_route_id
    assert alternative.used_tools == ["conversation_snapshot", "deepseek"]
    assert calls == 1

    refreshed = await service.answer(
        AiTravelRequest(
            question="从站点2到站点5怎么走",
            conversation_id=first.conversation_id,
        )
    )
    assert refreshed.resolved_slots["start_station_id"] == 2
    assert refreshed.resolved_slots["end_station_id"] == 5
    assert "recommend_routes" in refreshed.used_tools
    assert calls == 2

    preference_refreshed = await service.answer(
        AiTravelRequest(
            question="改成最快的方案",
            conversation_id=first.conversation_id,
        )
    )
    assert preference_refreshed.mode == AiMode.SUGGEST
    assert preference_refreshed.resolved_slots["preference"] == "fastest"
    assert "recommend_routes" in preference_refreshed.used_tools
    assert calls == 3


@pytest.mark.asyncio
async def test_ai_service_explain_without_snapshot_returns_clarification():
    service = AiTravelService(
        _recommendation_service(),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    result = await service.answer(AiTravelRequest(question="为什么推荐这条？"))

    assert result.mode == AiMode.EXPLAIN
    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert result.missing_fields == ["conversation_id", "context.items"]
    assert result.conversation_id


def test_default_client_is_built_from_loaded_settings(monkeypatch):
    monkeypatch.setattr(
        ai_service_module,
        "settings",
        SimpleNamespace(
            deepseek_api_key="sk-test",
            deepseek_base_url="https://api.deepseek.com",
            deepseek_model="deepseek-v4-flash",
            deepseek_timeout_seconds=20.0,
            deepseek_max_tokens=700,
            deepseek_temperature=0.2,
        ),
    )

    client = AiTravelService._build_default_client()

    assert isinstance(client, DeepSeekClient)
    assert client.config.api_key == "sk-test"
    assert client.config.model == "deepseek-v4-flash"


@pytest.mark.asyncio
async def test_suggest_recommends_evidence_zero_and_returns_all_six_routes():
    routes = [_make_route(index, eta=float(index), score=90.0 - index) for index in range(1, 7)]
    fake_client = FakeDeepSeekClient()
    service = AiTravelService(
        StaticRecommender(routes),
        client=fake_client,
        store=ConversationStore(),
    )

    result = await service.answer(
        AiTravelRequest(question="从站点1到站点2怎么走，想舒适一点")
    )

    assert result.recommended_route_id == "route_1"
    assert [route.route_id for route in result.related_routes] == [
        f"route_{index}" for index in range(1, 7)
    ]
    prompt = fake_client.messages[1]["content"]
    assert '"recommended_route_id":"route_1"' in prompt
    assert '"primary_route_must_be_evidence_route_zero":true' in prompt
    assert '"load_score":90' in prompt
    assert "evidence.routes[0] 是后端首选" in prompt


def test_limit_evidence_routes_keeps_recommendation_outside_first_six():
    routes = [_make_route(index) for index in range(1, 8)]

    limited = _limit_evidence_routes(routes, "route_7")

    assert len(limited) == 6
    assert "route_7" in {route.route_id for route in limited}
    assert len({route.route_id for route in limited}) == 6


@pytest.mark.asyncio
async def test_suggest_re_scores_page_context_with_requested_preference():
    comfort_first = _make_route(2, score=95.0)
    balanced_first = _make_route(1, score=90.0)
    recommender = StaticRecommender([comfort_first, balanced_first])
    service = AiTravelService(
        recommender,
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    result = await service.answer(
        AiTravelRequest(
            question="从站点1到站点2，不太挤",
            start_station_id=1,
            end_station_id=2,
            preference="comfort",
            context={
                "items": [
                    balanced_first.model_dump(mode="json"),
                    comfort_first.model_dump(mode="json"),
                ]
            },
        )
    )

    assert recommender.calls == 1
    assert result.recommended_route_id == "route_2"
    assert result.related_routes[0].route_id == "route_2"
    assert result.resolved_slots["preference"] == "comfort"


@pytest.mark.asyncio
async def test_alternative_skips_long_wait_and_rotates_candidates():
    routes = [
        _make_route(1, eta=1.0, score=90.0),
        _make_route(2, eta=38.8, score=89.0),
        _make_route(3, eta=5.0, score=88.0),
    ]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )
    first = await service.answer(AiTravelRequest(question="从站点1到站点2怎么走"))
    assert first.recommended_route_id == "route_1"

    alternative = await service.answer(
        AiTravelRequest(question="换一条", conversation_id=first.conversation_id)
    )

    assert alternative.recommended_route_id == "route_3"
    assert alternative.related_routes[0].route_id == "route_3"
    assert all(route.route_id != "route_2" for route in alternative.related_routes)
    assert alternative.related_routes[0].predicted_eta_minutes <= 20

    second_alternative = await service.answer(
        AiTravelRequest(question="换一条", conversation_id=first.conversation_id)
    )
    assert second_alternative.recommended_route_id == "route_1"

    exhausted = await service.answer(
        AiTravelRequest(question="换一条", conversation_id=first.conversation_id)
    )
    assert exhausted.status == AiTravelStatus.COMPLETED
    assert exhausted.related_routes == []
    assert exhausted.recommended_route_id is None
    assert "没有更合适的备选路线" in exhausted.answer


@pytest.mark.asyncio
async def test_alternative_returns_no_candidate_when_all_are_slow():
    routes = [
        _make_route(1, eta=1.0, score=90.0),
        _make_route(2, eta=31.0, score=90.0),
        _make_route(3, eta=25.0, score=86.0),
    ]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )
    first = await service.answer(AiTravelRequest(question="从站点1到站点2怎么走"))

    alternative = await service.answer(
        AiTravelRequest(question="换一条", conversation_id=first.conversation_id)
    )

    assert alternative.status == AiTravelStatus.COMPLETED
    assert alternative.related_routes == []
    assert "没有更合适的备选路线" in alternative.answer


@pytest.mark.asyncio
async def test_fallback_uses_recommended_route_instead_of_highest_score():
    routes = [
        _make_route(1, score=80.0),
        _make_route(2, score=99.0),
    ]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FailingDeepSeekClient(),
        store=ConversationStore(),
    )

    result = await service.answer(
        AiTravelRequest(question="从站点1到站点2怎么走，想舒适一点")
    )

    assert result.fallback is True
    assert result.recommended_route_id == "route_1"
    assert result.related_routes[0].route_id == "route_1"
    assert "Bus 1" in result.answer
    assert "Bus 2" not in result.answer


def test_orchestrator_natural_route_requests_enter_suggest():
    orchestrator = RuleBasedTravelOrchestrator()

    cases = [
        ("从站点59009到59049", "suggest", "recommend", 59009, 59049),
        ("从站点59009到59049，想舒适一点", "suggest", "recommend", 59009, 59049),
        ("从59009到59049最快", "suggest", "recommend", 59009, 59049),
        ("帮我找一条从59009到59049的路线", "suggest", "recommend", 59009, 59049),
        ("去59049怎么走", "suggest", "recommend", None, 59049),
        ("从站点59009怎么走", "suggest", "recommend", 59009, None),
        ("下一班车多久到", "qa", "answer", None, None),
    ]
    for question, mode, action, start, end in cases:
        resolution = orchestrator.resolve(AiTravelRequest(question=question), None)
        assert resolution.mode.value == mode, question
        assert resolution.action == action, question
        assert resolution.start_station_id == start, question
        assert resolution.end_station_id == end, question


def test_orchestrator_keeps_explicit_qa_mode_and_non_route_questions():
    orchestrator = RuleBasedTravelOrchestrator()

    explicit = orchestrator.resolve(
        AiTravelRequest(mode=AiMode.QA, question="从59009到59049"),
        None,
    )
    assert explicit.mode == AiMode.QA

    weather = orchestrator.resolve(
        AiTravelRequest(question="从59009到59049的天气怎么样"),
        None,
    )
    assert weather.mode == AiMode.QA


@pytest.mark.parametrize("text", ["不太挤", "不拥挤", "宽松", "人少", "客流低", "有座"])
def test_orchestrator_extracts_comfort_synonyms(text):
    orchestrator = RuleBasedTravelOrchestrator()

    resolution = orchestrator.resolve(AiTravelRequest(question=text), None)

    assert resolution.preference == Preference.COMFORT


def test_explicit_balanced_preference_does_not_match_place_names():
    assert _extract_preference("从综合市场到 Bugis 怎么走") is None
    assert _extract_preference("综合一点") == Preference.BALANCED
    assert _extract_preference("按均衡方案走") == Preference.BALANCED


@pytest.mark.asyncio
async def test_no_alternative_keeps_conversation_preference():
    routes = [
        _make_route(1, eta=1.0, score=90.0),
        _make_route(2, eta=38.8, score=89.0),
    ]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )
    first = await service.answer(
        AiTravelRequest(question="从站点1到站点2，不太挤")
    )
    assert service.store.get(first.conversation_id).preference == Preference.COMFORT

    exhausted = await service.answer(
        AiTravelRequest(question="换一条", conversation_id=first.conversation_id)
    )

    assert "没有更合适的备选路线" in exhausted.answer
    assert service.store.get(first.conversation_id).preference == Preference.COMFORT


@pytest.mark.asyncio
async def test_alternative_uses_current_route_id_from_frontend_card():
    routes = [
        _make_route(1, eta=1.0, score=90.0),
        _make_route(2, eta=2.0, score=89.0),
        _make_route(3, eta=3.0, score=88.0),
    ]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )
    first = await service.answer(AiTravelRequest(question="从站点1到站点2怎么走"))

    alternative = await service.answer(
        AiTravelRequest(
            question="换一条",
            conversation_id=first.conversation_id,
            route_id="route_2",
        )
    )

    assert alternative.recommended_route_id != "route_2"
    assert alternative.recommended_route_id == "route_1"


@pytest.mark.asyncio
async def test_alternative_without_snapshot_skips_first_context_route():
    routes = [
        _make_route(1, eta=1.0, score=90.0),
        _make_route(2, eta=2.0, score=89.0),
        _make_route(3, eta=3.0, score=88.0),
    ]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    alternative = await service.answer(
        AiTravelRequest(
            question="换一条",
            context={"items": [route.model_dump(mode="json") for route in routes]},
        )
    )

    assert alternative.recommended_route_id == "route_2"
    assert alternative.related_routes[0].route_id != "route_1"


@pytest.mark.asyncio
async def test_explain_prefers_ai_scored_snapshot_over_page_context():
    snapshot_route = _make_route(1, score=95.0)
    stale_context_route = _make_route(1, score=70.0)
    service = AiTravelService(
        StaticRecommender([snapshot_route]),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )
    first = await service.answer(
        AiTravelRequest(question="从站点1到站点2怎么走")
    )

    explained = await service.answer(
        AiTravelRequest(
            question="为什么推荐这条路线？",
            conversation_id=first.conversation_id,
            route_id="route_1",
            context={"items": [stale_context_route.model_dump(mode="json")]},
        )
    )

    assert explained.recommended_route_id == "route_1"
    assert explained.related_routes[0].experience_score == 95.0


@pytest.mark.asyncio
async def test_explain_miss_returns_at_most_six_related_routes():
    routes = [_make_route(index) for index in range(1, 9)]
    service = AiTravelService(
        StaticRecommender(routes),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    result = await service.answer(
        AiTravelRequest(
            mode=AiMode.EXPLAIN,
            question="为什么推荐这条？",
            route_id="route_missing",
            context={"items": [route.model_dump(mode="json") for route in routes]},
        )
    )

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert len(result.related_routes) == 6


@pytest.mark.asyncio
async def test_recommend_failure_falls_back_to_page_context():
    context_route = _make_route(1)
    service = AiTravelService(
        FailingRecommender(),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    result = await service.answer(
        AiTravelRequest(
            question="从站点1到站点2怎么走",
            start_station_id=1,
            end_station_id=2,
            context={"items": [context_route.model_dump(mode="json")]},
        )
    )

    assert result.status == AiTravelStatus.COMPLETED
    assert result.related_routes[0].route_id == "route_1"
    assert result.used_tools == ["provided_route_context", "deepseek"]


@pytest.mark.asyncio
async def test_recommend_failure_without_context_returns_clarification():
    service = AiTravelService(
        FailingRecommender(),
        client=FakeDeepSeekClient(),
        store=ConversationStore(),
    )

    result = await service.answer(
        AiTravelRequest(
            question="从站点1到站点2怎么走",
            start_station_id=1,
            end_station_id=2,
        )
    )

    assert result.status == AiTravelStatus.NEEDS_CLARIFICATION
    assert result.related_routes == []


def test_page_journey_ids_do_not_turn_plain_qa_into_recommendation():
    orchestrator = RuleBasedTravelOrchestrator()

    plain_qa = orchestrator.resolve(
        AiTravelRequest(
            question="下一班车多久到",
            start_station_id=59009,
            end_station_id=59049,
        ),
        None,
    )
    assert plain_qa.mode == AiMode.QA

    route_preference = orchestrator.resolve(
        AiTravelRequest(
            question="哪条最快",
            start_station_id=59009,
            end_station_id=59049,
        ),
        None,
    )
    assert route_preference.mode == AiMode.SUGGEST
    assert route_preference.action == "recommend"
    assert route_preference.preference == Preference.FASTEST


def test_non_route_words_block_suggest_words_and_numeric_false_positives():
    orchestrator = RuleBasedTravelOrchestrator()

    weather = orchestrator.resolve(
        AiTravelRequest(question="帮我查一下从59009到59049的天气"),
        None,
    )
    assert weather.mode == AiMode.QA

    assert _extract_station_id("我8点到2号门", is_start=False) is None
    assert _extract_station_id("下一班车到2号站台要多久", is_start=False) is None
    assert _extract_station_id("去59049怎么走", is_start=False) == 59049


@pytest.mark.asyncio
async def test_ai_service_resolves_free_text_station_names():
    service = AiTravelService(
        _recommendation_service(),
        client=FakeDeepSeekClient(),
    )

    result = await service.answer(
        AiTravelRequest(question="从东门站到创新中心站怎么走")
    )

    assert result.status == AiTravelStatus.COMPLETED
    assert result.fallback is False
    assert result.resolved_slots["start_station_id"] == 1
    assert result.resolved_slots["end_station_id"] == 12
    assert result.recommended_route_id
    assert result.related_routes
