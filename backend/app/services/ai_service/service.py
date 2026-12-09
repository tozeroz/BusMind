from __future__ import annotations

import inspect
import logging
import sys
import time
from pathlib import Path
from threading import RLock
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.intelligence_exceptions import BusinessError
from app.core.intelligence_settings import settings
from app.schemas.ai_travel import (
    AiMode,
    AiTravelRequest,
    AiTravelResult,
    AiTravelStatus,
)
from app.schemas.recommendation import RecommendRoutesRequest, RouteRecommendation
from app.services.recommend_service import RecommendationService
from app.services.ai_service.orchestration import (
    ConversationSnapshot,
    ConversationStore,
    IntentResolution,
    RuleBasedTravelOrchestrator,
    conversation_store,
)
from app.services.ai_service.station_resolution import (
    StationNameClarification,
    build_ambiguous_answer,
    build_not_found_answer,
    extract_station_name_plan,
    resolve_station_name,
)
from app.services.ai_service.comparison import (
    build_comparison_answer,
    extract_line_numbers,
    select_routes_for_comparison,
)
from app.services.ai_service.faq import CAPABILITY_ANSWER, find_faq_entry
from app.services.ai_service.weather_context import (
    build_weather_answer,
    build_weather_reminder,
    summarize_overview,
)
from app.services.ai_service.personalization import (
    UserProfile,
    apply_personalization,
    build_profile,
)
from llm.prompts.travel_assistant import SYSTEM_PROMPT, build_user_prompt
from llm.providers.deepseek import DeepSeekClient, DeepSeekConfig, DeepSeekError

logger = logging.getLogger(__name__)

_PROFILE_CACHE_TTL_SECONDS = 300.0
_profile_cache: dict[int, tuple[float, UserProfile]] = {}
_profile_cache_lock = RLock()


def _profile_cache_get(user_id: int) -> UserProfile | None:
    now = time.monotonic()
    with _profile_cache_lock:
        item = _profile_cache.get(user_id)
        if item is None:
            return None
        expires_at, profile = item
        if expires_at <= now:
            _profile_cache.pop(user_id, None)
            return None
        return profile


def _profile_cache_put(user_id: int, profile: UserProfile) -> None:
    with _profile_cache_lock:
        _profile_cache[user_id] = (
            time.monotonic() + _PROFILE_CACHE_TTL_SECONDS,
            profile,
        )


def invalidate_profile_cache(user_id: int | None = None) -> None:
    """Drop cached profiles (all users, or one)."""

    with _profile_cache_lock:
        if user_id is None:
            _profile_cache.clear()
        else:
            _profile_cache.pop(user_id, None)


class AiTravelService:
    def __init__(
        self,
        recommendation_service: RecommendationService,
        client: DeepSeekClient | Any | None = None,
        store: ConversationStore | None = None,
        orchestrator: RuleBasedTravelOrchestrator | None = None,
        weather_provider: Any | None = None,
        history_provider: Any | None = None,
    ) -> None:
        self.recommendation_service = recommendation_service
        self.client = client if client is not None else self._build_default_client()
        self.store = store or conversation_store
        self.orchestrator = orchestrator or RuleBasedTravelOrchestrator()
        self.weather_provider = weather_provider
        self.history_provider = history_provider

    async def answer(self, request: AiTravelRequest) -> AiTravelResult:
        snapshot = self.store.get(request.conversation_id)
        conversation_id = (
            snapshot.conversation_id if snapshot is not None else self.store.create_id()
        )
        resolution = self.orchestrator.resolve(request, snapshot)
        if request.mode is None and (
            request.start_station_id is None or request.end_station_id is None
        ):
            before_ids = (request.start_station_id, request.end_station_id)
            request, named_pair, name_clarification = await self._resolve_named_stations(
                request
            )
            if name_clarification is not None:
                return self._clarification_result(
                    request.model_copy(update={"mode": AiMode.SUGGEST}),
                    [name_clarification.missing_field],
                    name_clarification.answer,
                    conversation_id=conversation_id,
                    resolved_slots={},
                )
            if (request.start_station_id, request.end_station_id) != before_ids:
                # Re-run intent resolution now that names have ids; this also
                # upgrades "从 A 到 B" from QA to SUGGEST/recommend.
                resolution = self.orchestrator.resolve(
                    request,
                    snapshot,
                    has_named_station_pair=named_pair,
                )
        effective_request = request.model_copy(
            update={
                "mode": resolution.mode,
                "start_station_id": resolution.start_station_id,
                "end_station_id": resolution.end_station_id,
                "preference": resolution.preference,
                "route_id": resolution.route_id,
            }
        )
        resolved_slots = _resolved_slots(resolution)

        if resolution.action == "faq":
            entry = find_faq_entry(request.question)
            if entry is not None:
                # Stable policy answers are deterministic: no model call, no
                # realtime data, then keep the conversation for follow-ups.
                self.store.save(
                    ConversationSnapshot(
                        conversation_id=conversation_id,
                        routes=list(snapshot.routes) if snapshot is not None else [],
                        start_station_id=(
                            resolution.start_station_id
                            or (snapshot.start_station_id if snapshot else None)
                        ),
                        end_station_id=(
                            resolution.end_station_id
                            or (snapshot.end_station_id if snapshot else None)
                        ),
                        preference=resolution.preference,
                        selected_route_id=(
                            snapshot.selected_route_id if snapshot else None
                        ),
                        alternative_history=(
                            list(snapshot.alternative_history) if snapshot else []
                        ),
                    )
                )
                return AiTravelResult(
                    answer=entry.render(),
                    mode=AiMode.QA,
                    status=AiTravelStatus.COMPLETED,
                    used_tools=["faq_knowledge_base"],
                    related_routes=[],
                    recommended_route_id=None,
                    reminders=[],
                    fallback=False,
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )

        if resolution.action == "weather":
            summary = await self._load_weather()
            if summary is None:
                return AiTravelResult(
                    answer=(
                        "暂时拿不到天气数据（NEA 接口不可用或未配置）。"
                        "可以先告诉我起点和终点，我按常规时间给候选路线，你再决定要不要提前出门。"
                    ),
                    mode=AiMode.QA,
                    status=AiTravelStatus.DEGRADED,
                    used_tools=[],
                    related_routes=[],
                    recommended_route_id=None,
                    reminders=["天气数据源暂不可用"],
                    fallback=True,
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            return AiTravelResult(
                answer=build_weather_answer(summary),
                mode=AiMode.QA,
                status=AiTravelStatus.COMPLETED,
                used_tools=["weather_overview"],
                related_routes=[],
                recommended_route_id=None,
                reminders=[],
                fallback=False,
                conversation_id=conversation_id,
                resolved_slots=resolved_slots,
            )

        routes = _extract_routes_from_context(request.context)
        context_routes = list(routes)
        used_tools: list[str] = []
        evidence_source = "request_context" if routes else "none"
        alternative_pool: list[RouteRecommendation] | None = None

        if (
            snapshot is not None
            and snapshot.routes
            and (
                resolution.action == "alternative"
                or resolution.mode == AiMode.EXPLAIN
            )
        ):
            # Multi-turn explain/alternative should use the AI-scored snapshot,
            # not the page's older search context, so metrics match the card.
            routes = list(snapshot.routes)
            evidence_source = "conversation_snapshot"
        elif (
            not routes
            and snapshot is not None
            and snapshot.routes
            and resolution.action != "recommend"
        ):
            routes = list(snapshot.routes)
            evidence_source = "conversation_snapshot"

        if resolution.action == "alternative":
            if not routes:
                return self._clarification_result(
                    effective_request,
                    ["conversation_id"],
                    "当前会话里还没有推荐路线。请先提供起点和终点，让我先生成候选方案。",
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            alternative_pool = list(routes)
            selected = _select_alternative_route(
                routes,
                snapshot,
                resolution.route_index,
                current_route_id=resolution.route_id,
            )
            if selected is None:
                return self._no_alternative_result(
                    effective_request,
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                    snapshot=snapshot,
                )
            routes = [selected]
            used_tools = ["conversation_snapshot"]
            evidence_source = "conversation_snapshot"

        elif resolution.action == "compare":
            # "比较 Bus 852 和 Bus 854": reuse evidence when available, otherwise
            # score the OD once and compare the returned candidates.
            if not routes:
                missing_fields = _missing_station_fields(effective_request)
                if missing_fields:
                    return self._clarification_result(
                        effective_request,
                        missing_fields,
                        _missing_fields_answer(missing_fields),
                        conversation_id=conversation_id,
                        resolved_slots=resolved_slots,
                    )
                try:
                    recommendation = await self.recommendation_service.recommend(
                        RecommendRoutesRequest(
                            start_station_id=effective_request.start_station_id,
                            end_station_id=effective_request.end_station_id,
                            preference=effective_request.preference,
                        )
                    )
                except BusinessError as exc:
                    logger.warning("Comparison recommendation failed: %s", exc)
                    return self._clarification_result(
                        effective_request,
                        ["start_station_id", "end_station_id"],
                        "暂时拿不到可用于对比的候选路线，请稍后重试或换一对起终点。",
                        conversation_id=conversation_id,
                        resolved_slots=resolved_slots,
                    )
                routes = recommendation.items
                used_tools = [
                    "eta",
                    "passenger_load_prediction",
                    "travel_experience_evaluate",
                    "recommend_routes",
                ]
                evidence_source = "recommendation_service"

            compared, matched = select_routes_for_comparison(
                routes, extract_line_numbers(effective_request.question)
            )
            if len(compared) < 2:
                return self._clarification_result(
                    effective_request,
                    ["route_id"],
                    "目前只有一条候选路线，没法做对比。请换一对起终点，或直接告诉我要比较的线路（例如「比较 Bus 852 和 Bus 854」）。",
                    related_routes=_limit_evidence_routes(routes, None),
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )

            self.store.save(
                ConversationSnapshot(
                    conversation_id=conversation_id,
                    routes=list(compared),
                    start_station_id=effective_request.start_station_id,
                    end_station_id=effective_request.end_station_id,
                    preference=effective_request.preference,
                    selected_route_id=None,
                    alternative_history=(
                        list(snapshot.alternative_history) if snapshot is not None else []
                    ),
                )
            )
            return AiTravelResult(
                answer=build_comparison_answer(compared, matched=matched),
                mode=AiMode.SUGGEST,
                status=AiTravelStatus.COMPLETED,
                used_tools=[*used_tools, "route_comparison"],
                related_routes=_limit_evidence_routes(list(compared), None),
                recommended_route_id=None,
                reminders=["客载为预测值，实际以到站车辆为准"],
                fallback=False,
                conversation_id=conversation_id,
                resolved_slots=resolved_slots,
            )

        elif resolution.mode == AiMode.SUGGEST and (
            not routes
            or (
                resolution.action == "recommend"
                and effective_request.start_station_id is not None
                and effective_request.end_station_id is not None
            )
        ):
            # A fresh route request must be re-scored with the requested
            # preference; page-provided context is in the previous sort order.
            missing_fields = _missing_station_fields(effective_request)
            if missing_fields:
                return self._clarification_result(
                    effective_request,
                    missing_fields,
                    _missing_fields_answer(missing_fields),
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            try:
                recommendation = await self.recommendation_service.recommend(
                    RecommendRoutesRequest(
                        start_station_id=effective_request.start_station_id,
                        end_station_id=effective_request.end_station_id,
                        preference=effective_request.preference,
                    )
                )
            except BusinessError as exc:
                logger.warning("Recommendation failed; falling back to context: %s", exc)
                fallback_routes = context_routes or (
                    list(snapshot.routes) if snapshot is not None else []
                )
                if not fallback_routes:
                    return self._clarification_result(
                        effective_request,
                        ["start_station_id", "end_station_id"],
                        "暂时没有找到可用路线，请更换起终点或稍后重试。",
                        conversation_id=conversation_id,
                        resolved_slots=resolved_slots,
                    )
                routes = list(fallback_routes)
                used_tools = [
                    "provided_route_context"
                    if context_routes
                    else "conversation_snapshot"
                ]
                evidence_source = (
                    "request_context" if context_routes else "conversation_snapshot"
                )
            else:
                routes = recommendation.items
                used_tools = [
                    "eta",
                    "passenger_load_prediction",
                    "travel_experience_evaluate",
                    "recommend_routes",
                ]
                evidence_source = "recommendation_service"
        elif routes:
            used_tools = [
                "conversation_snapshot"
                if evidence_source == "conversation_snapshot"
                else "provided_route_context"
            ]

        if resolution.mode == AiMode.EXPLAIN:
            if not routes:
                return self._clarification_result(
                    effective_request,
                    ["conversation_id", "context.items"],
                    "当前没有可解释的推荐快照。请先查询路线，或传入推荐结果。",
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            selected_route_id = resolution.route_id or (
                snapshot.selected_route_id if snapshot else None
            )
            if resolution.route_index is not None and resolution.route_index < len(routes):
                selected_route_id = routes[resolution.route_index].route_id
            if selected_route_id is None:
                selected_route_id = routes[0].route_id
            matched = [route for route in routes if route.route_id == selected_route_id]
            if not matched:
                return self._clarification_result(
                    effective_request,
                    ["route_id"],
                    "当前推荐结果中没有找到指定路线，请重新选择一条候选路线后再询问。",
                    related_routes=_limit_evidence_routes(routes, None),
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            routes = matched
            effective_request = effective_request.model_copy(
                update={"route_id": selected_route_id}
            )
            resolved_slots["route_id"] = selected_route_id

        if resolution.mode == AiMode.QA and not routes:
            if _is_route_request(effective_request.question):
                # "哪条路线最快" 没有起终点时属于路线推荐，应追问起点/终点，
                # 而不是回「不在能力范围内」或「查实时信息」。
                missing_stations = ["start_station_id", "end_station_id"]
                return self._clarification_result(
                    effective_request,
                    missing_stations,
                    _missing_fields_answer(missing_stations),
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            answer = _context_question_answer(effective_request.question)
            if answer == CAPABILITY_ANSWER:
                # Out-of-scope questions are answered, not treated as a missing
                # slot: returning needs_clarification would ask for 起点/终点.
                return AiTravelResult(
                    answer=answer,
                    mode=AiMode.QA,
                    status=AiTravelStatus.COMPLETED,
                    used_tools=[],
                    related_routes=[],
                    recommended_route_id=None,
                    reminders=[],
                    fallback=False,
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                )
            return self._clarification_result(
                effective_request,
                ["context.items"],
                answer,
                conversation_id=conversation_id,
                resolved_slots=resolved_slots,
            )

        personalization_payload: dict[str, Any] | None = None
        personalization_allowed = effective_request.personalization_enabled is not False
        if personalization_allowed and effective_request.user_id is not None and routes:
            profile = await self._load_profile(effective_request.user_id)
            if profile is not None:
                origin_name = routes[0].boarding_station.station_name
                destination_name = routes[0].alighting_station.station_name
                routes, personalization_payload = apply_personalization(
                    routes,
                    profile,
                    origin=origin_name,
                    destination=destination_name,
                )

        recommended_route_id = routes[0].route_id if routes else None
        routes = _limit_evidence_routes(routes, recommended_route_id)
        weather_summary = await self._load_weather()
        evidence_context = _build_evidence_context(
            effective_request,
            routes,
            source=evidence_source,
            recommended_route_id=recommended_route_id,
            weather=weather_summary,
        )
        reminders = self._build_reminders(routes)
        if weather_summary is not None:
            weather_reminder = build_weather_reminder(weather_summary)
            if weather_reminder:
                reminders.append(weather_reminder)

        selected_route_id = recommended_route_id
        snapshot_routes = (
            alternative_pool
            if alternative_pool is not None
            else list(snapshot.routes)
            if snapshot is not None
            and snapshot.routes
            and evidence_source == "conversation_snapshot"
            else list(routes)
        )
        alternative_history = (
            []
            if evidence_source == "recommendation_service"
            else list(snapshot.alternative_history) if snapshot is not None else []
        )
        if resolution.action == "alternative" and recommended_route_id:
            alternative_history.append(recommended_route_id)
        self.store.save(
            ConversationSnapshot(
                conversation_id=conversation_id,
                routes=snapshot_routes,
                start_station_id=effective_request.start_station_id,
                end_station_id=effective_request.end_station_id,
                preference=effective_request.preference,
                selected_route_id=selected_route_id,
                alternative_history=alternative_history,
            )
        )

        if self.client is not None:
            try:
                answer = await self.client.chat(
                    [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": build_user_prompt(
                                resolution.mode.value,
                                effective_request.question,
                                evidence_context,
                            ),
                        },
                    ]
                )
                return AiTravelResult(
                    answer=answer,
                    mode=resolution.mode,
                    status=AiTravelStatus.COMPLETED,
                    used_tools=[*used_tools, "deepseek"],
                    related_routes=routes,
                    recommended_route_id=recommended_route_id,
                    reminders=reminders,
                    fallback=False,
                    conversation_id=conversation_id,
                    resolved_slots=resolved_slots,
                    personalization=personalization_payload,
                )
            except DeepSeekError as exc:
                # Provider details stay in server logs; the user-facing reminder
                # must not leak credentials, URLs or HTTP error bodies.
                logger.warning("DeepSeek call failed; using local fallback: %s", exc)
                reminders.append("AI 服务暂不可用，已使用本地结果")

        return AiTravelResult(
            answer=self._fallback_answer(
                effective_request,
                routes,
                recommended_route_id=recommended_route_id,
            ),
            mode=resolution.mode,
            status=AiTravelStatus.DEGRADED,
            used_tools=used_tools,
            related_routes=routes,
            recommended_route_id=recommended_route_id,
            reminders=reminders,
            fallback=True,
            conversation_id=conversation_id,
            resolved_slots=resolved_slots,
            personalization=personalization_payload,
        )

    async def _resolve_named_stations(
        self,
        request: AiTravelRequest,
    ) -> tuple[AiTravelRequest, bool, StationNameClarification | None]:
        """Resolve free-text station names into ids before intent parsing.

        Returns ``(request, has_pair, clarification)``.  A clarification means
        the name was unknown or matched several stations; the caller returns it
        without calling the recommendation service or the model.
        """

        plan = extract_station_name_plan(request.question)
        if plan.start_name is None and plan.end_name is None:
            return request, False, None

        gateway = getattr(self.recommendation_service, "gateway", None)
        search_stations = getattr(gateway, "search_stations", None)
        if search_stations is None:
            return request, False, None

        updates: dict[str, int] = {}
        for side, name, id_field in (
            ("start", plan.start_name, "start_station_id"),
            ("end", plan.end_name, "end_station_id"),
        ):
            if name is None or getattr(request, id_field) is not None:
                continue

            try:
                candidates = search_stations(name, 8)
                if inspect.isawaitable(candidates):
                    candidates = await candidates
            except Exception as exc:  # pragma: no cover - depends on live database
                logger.warning("station name search failed for %r: %s", name, exc)
                return request, False, None

            match = resolve_station_name(name, candidates or [])
            if match.kind == "resolved" and match.station is not None:
                updates[id_field] = match.station.station_id
                continue

            missing_field = f"{side}_station_name"
            if match.kind == "ambiguous":
                return request, False, StationNameClarification(
                    missing_field,
                    build_ambiguous_answer(name, match.candidates),
                )
            return request, False, StationNameClarification(
                missing_field,
                build_not_found_answer(name),
            )

        if not updates:
            return request, False, None

        updated = request.model_copy(update=updates)
        has_pair = (
            updated.start_station_id is not None
            and updated.end_station_id is not None
        )
        return updated, has_pair, None

    async def _load_profile(self, user_id: int) -> UserProfile | None:
        """Aggregate the user's history, cached for 5 minutes."""

        cached = _profile_cache_get(user_id)
        if cached is not None:
            return cached
        if self.history_provider is None:
            return None
        try:
            records = self.history_provider(user_id)
            if inspect.isawaitable(records):
                records = await records
        except Exception as exc:  # pragma: no cover - depends on live database
            logger.warning("personalization history failed for user %s: %s", user_id, exc)
            return None
        profile = build_profile(records)
        if profile is None:
            return None
        _profile_cache_put(user_id, profile)
        return profile

    async def _load_weather(self) -> dict[str, Any] | None:
        """Best-effort weather summary; never blocks or fails the answer."""

        if self.weather_provider is None:
            return None
        try:
            overview = self.weather_provider()
            if inspect.isawaitable(overview):
                overview = await overview
        except Exception as exc:  # pragma: no cover - depends on live NEA API
            logger.warning("weather provider failed: %s", exc)
            return None
        return summarize_overview(overview)

    def _clarification_result(
        self,
        request: AiTravelRequest,
        missing_fields: list[str],
        answer: str,
        *,
        related_routes: list[RouteRecommendation] | None = None,
        conversation_id: str,
        resolved_slots: dict[str, Any],
    ) -> AiTravelResult:
        routes = related_routes or []
        current = self.store.get(conversation_id)
        stored_routes = list(current.routes) if current and current.routes else list(routes)
        self.store.save(
            ConversationSnapshot(
                conversation_id=conversation_id,
                routes=stored_routes,
                start_station_id=request.start_station_id
                or (current.start_station_id if current else None),
                end_station_id=request.end_station_id
                or (current.end_station_id if current else None),
                preference=request.preference,
                selected_route_id=(
                    current.selected_route_id
                    if current and current.selected_route_id
                    else (routes[0].route_id if routes else None)
                ),
                alternative_history=(
                    list(current.alternative_history) if current is not None else []
                ),
            )
        )
        return AiTravelResult(
            answer=answer,
            mode=request.mode,
            status=AiTravelStatus.NEEDS_CLARIFICATION,
            missing_fields=missing_fields,
            used_tools=[],
            related_routes=routes,
            reminders=[],
            fallback=False,
            conversation_id=conversation_id,
            resolved_slots=resolved_slots,
        )

    def _no_alternative_result(
        self,
        request: AiTravelRequest,
        *,
        conversation_id: str,
        resolved_slots: dict[str, Any],
        snapshot: ConversationSnapshot | None,
    ) -> AiTravelResult:
        current_id = snapshot.selected_route_id if snapshot else None
        current_route = next(
            (
                route
                for route in (snapshot.routes if snapshot else [])
                if route.route_id == current_id
            ),
            None,
        )
        current_text = (
            "当前推荐仍是 "
            + " → ".join(segment.line_name for segment in current_route.segments)
            + "。"
            if current_route is not None
            else ""
        )
        self.store.save(
            ConversationSnapshot(
                conversation_id=conversation_id,
                routes=list(snapshot.routes) if snapshot else [],
                start_station_id=request.start_station_id,
                end_station_id=request.end_station_id,
                preference=request.preference,
                selected_route_id=current_id,
                alternative_history=(
                    list(snapshot.alternative_history) if snapshot else []
                ),
            )
        )
        return AiTravelResult(
            answer=(
                "没有更合适的备选路线。"
                + current_text
                + "其余候选要么已经看过，要么等车时间或体验分不理想，"
                "继续等待当前方案会更稳妥。"
            ),
            mode=request.mode,
            status=AiTravelStatus.COMPLETED,
            used_tools=["conversation_snapshot"],
            related_routes=[],
            recommended_route_id=None,
            reminders=[],
            fallback=False,
            conversation_id=conversation_id,
            resolved_slots=resolved_slots,
        )

    @staticmethod
    def _build_default_client() -> DeepSeekClient | None:
        if not settings.deepseek_api_key:
            logger.info("DeepSeek client disabled: DEEPSEEK_API_KEY is not configured")
            return None
        return DeepSeekClient(
            DeepSeekConfig(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
                model=settings.deepseek_model,
                timeout_seconds=settings.deepseek_timeout_seconds,
                max_tokens=settings.deepseek_max_tokens,
                temperature=settings.deepseek_temperature,
            )
        )

    @staticmethod
    def _fallback_answer(
        request: AiTravelRequest,
        routes: list[RouteRecommendation],
        *,
        recommended_route_id: str | None,
    ) -> str:
        if not routes:
            if request.mode == AiMode.QA:
                return "当前没有可核验的线路、ETA 或客载数据。请先查询路线，或在 context 中传入推荐结果。"
            if request.mode == AiMode.EXPLAIN:
                return "未找到该路线的结构化结果，暂时无法解释。请把 recommend-routes 的返回结果放入 context。"
            return "暂未获得候选路线，请检查起终点或数据服务后重试。"

        best = next(
            (
                route
                for route in routes
                if recommended_route_id is not None
                and route.route_id == recommended_route_id
            ),
            routes[0],
        )
        line_names = " → ".join(segment.line_name for segment in best.segments)
        load_text = {
            "seats_available": "预计有座位",
            "standing_available": "预计可站立",
            "limited_standing": "预计较拥挤",
        }.get(best.predicted_load.predicted_load_level.value, "客载状态未知")
        return (
            f"建议选择 {line_names}。预计约 {best.predicted_eta_minutes:.1f} 分钟后到达上车站，"
            f"{load_text}，步行约 {best.walk_time_minutes:.1f} 分钟，"
            f"换乘 {best.transfer_count} 次，出行体验分 {best.experience_score:.1f}。"
        )

    @staticmethod
    def _build_reminders(routes: list[RouteRecommendation]) -> list[str]:
        reminders: list[str] = []
        if any(
            route.predicted_load.predicted_load_level.value == "limited_standing"
            for route in routes
        ):
            reminders.append("部分方案预计较拥挤，建议预留候车时间或选择宽松方案")
        if any(route.walk_time_minutes > 12 for route in routes):
            reminders.append("部分方案步行时间较长，请结合天气和体力选择")
        if any(route.transfer_count > 0 for route in routes):
            reminders.append("换乘方案需关注下车站点和下一段线路")
        return reminders


def _routes_to_evidence(routes: list[RouteRecommendation]) -> list[dict[str, Any]]:
    return [
        {
            "route_id": route.route_id,
            "line_names": [segment.line_name for segment in route.segments],
            "boarding_station": route.boarding_station.station_name,
            "alighting_station": route.alighting_station.station_name,
            "predicted_eta_minutes": route.predicted_eta_minutes,
            "predicted_load_level": route.predicted_load.predicted_load_level.value,
            "predicted_load_rate": route.predicted_load.predicted_load_rate,
            "load_score": route.predicted_load.load_score,
            "walk_time_minutes": route.walk_time_minutes,
            "transfer_count": route.transfer_count,
            "total_time_minutes": route.total_time_minutes,
            "experience_score": route.experience_score,
            "recommend_types": [item.value for item in route.recommend_types],
            "reason": route.reason,
        }
        for route in routes
    ]


def _build_evidence_context(
    request: AiTravelRequest,
    routes: list[RouteRecommendation],
    *,
    source: str,
    recommended_route_id: str | None,
    weather: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "contract_version": "1.0",
        "mode": request.mode.value,
        "query": {
            "preference": request.preference.value,
            "start_station_id": request.start_station_id,
            "end_station_id": request.end_station_id,
            "route_id": request.route_id,
        },
        "evidence": {
            "source": source,
            "recommended_route_id": recommended_route_id,
            "routes": _routes_to_evidence(routes),
            "weather": weather,
            "data_notes": {
                "load_is_prediction": True,
                "history_is_aggregated": True,
                "traffic_may_be_stale": True,
                "weather_is_context_only": True,
            },
        },
        "missing_information": [],
        "constraints": {
            "route_facts_are_authoritative": True,
            "model_must_not_recalculate_metrics": True,
            "model_must_not_invent_realtime_data": True,
            "primary_route_must_be_evidence_route_zero": True,
        },
    }


def _missing_station_fields(request: AiTravelRequest) -> list[str]:
    missing: list[str] = []
    if request.start_station_id is None:
        missing.append("start_station_id")
    if request.end_station_id is None:
        missing.append("end_station_id")
    return missing


_STATION_HINT = (
    "可以输入站名（例如 Yishun Int）、站码（例如 59009），"
    "或者直接说「从 A 到 B」。"
)

_REALTIME_QUESTION_HINTS = (
    "多久",
    "下一班",
    "下一趟",
    "到站",
    "等车",
    "几站",
    "挤",
    "客载",
    "满载",
    "准点",
)

# 没有起终点时，这些问题仍然属于「路线推荐」，应追问站点而不是回能力边界。
_ROUTE_INTENT_HINTS = (
    "路线",
    "线路",
    "推荐",
    "哪条",
    "哪个方案",
    "最快",
    "最舒适",
    "最舒服",
    "少走路",
    "少步行",
    "少换乘",
    "直达",
    "怎么走",
    "怎么去",
    "怎么坐",
    "出行方案",
    "规划",
)


def _is_route_request(question: str | None) -> bool:
    text = (question or "").casefold()
    return any(hint in text for hint in _ROUTE_INTENT_HINTS)


def _missing_fields_answer(missing_fields: list[str]) -> str:
    """Turn missing slots into a concrete, actionable question."""

    missing_start = "start_station_id" in missing_fields
    missing_end = "end_station_id" in missing_fields
    if missing_start and missing_end:
        return f"还差起点和终点：你从哪个站出发、到哪个站？{_STATION_HINT}"
    if missing_start:
        return f"还差起点：你从哪个站出发？{_STATION_HINT}"
    if missing_end:
        return f"还差终点：你要到哪个站？{_STATION_HINT}"
    return f"请补充站点信息。{_STATION_HINT}"


def _context_question_answer(question: str | None) -> str:
    """Answer a context-free question without the old one-size-fits-all text."""

    text = (question or "").casefold()
    if any(hint in text for hint in _REALTIME_QUESTION_HINTS):
        return (
            "要查实时信息，我需要知道具体站点或线路：你是在哪个站等车、想查哪条线？"
            + _STATION_HINT
        )
    return CAPABILITY_ANSWER


def _resolved_slots(resolution: IntentResolution) -> dict[str, Any]:
    return {
        "action": resolution.action,
        "start_station_id": resolution.start_station_id,
        "end_station_id": resolution.end_station_id,
        "preference": resolution.preference.value,
        "route_id": resolution.route_id,
    }


_ALTERNATIVE_MAX_ETA_MINUTES = 20.0
_ALTERNATIVE_SCORE_MARGIN = 8.0
_MAX_RELATED_ROUTES = 6


def _select_alternative_route(
    routes: list[RouteRecommendation],
    snapshot: ConversationSnapshot | None,
    requested_index: int | None,
    *,
    current_route_id: str | None = None,
) -> RouteRecommendation | None:
    if requested_index is not None and 0 <= requested_index < len(routes):
        return routes[requested_index]
    if not routes:
        return None

    current_id = current_route_id or (
        snapshot.selected_route_id if snapshot else None
    )
    if current_id is None and routes:
        # Cold start / backend restart: the page's current card is the first
        # context route, so never offer it again as the "alternative".
        current_id = routes[0].route_id
    seen = set(snapshot.alternative_history) if snapshot else set()
    candidates = [
        route
        for route in routes
        if route.route_id != current_id and route.route_id not in seen
    ]
    if not candidates:
        return None

    best_score = max(route.experience_score for route in routes)
    qualified = [
        route
        for route in candidates
        if route.predicted_eta_minutes <= _ALTERNATIVE_MAX_ETA_MINUTES
        and route.experience_score >= best_score - _ALTERNATIVE_SCORE_MARGIN
    ]
    if not qualified:
        return None
    # Prefer the best experience score, then the shortest wait.  The route id
    # keeps the rotation deterministic when scores tie.
    return max(
        qualified,
        key=lambda route: (
            route.experience_score,
            -route.predicted_eta_minutes,
            route.route_id,
        ),
    )


def _limit_evidence_routes(
    routes: list[RouteRecommendation],
    recommended_route_id: str | None,
) -> list[RouteRecommendation]:
    """Return every evidence route up to 6, always keeping the recommendation."""
    unique: list[RouteRecommendation] = []
    seen: set[str] = set()
    for route in routes:
        if route.route_id in seen:
            continue
        seen.add(route.route_id)
        unique.append(route)
    if len(unique) <= _MAX_RELATED_ROUTES:
        return unique

    limited = unique[:_MAX_RELATED_ROUTES]
    if recommended_route_id is not None and all(
        route.route_id != recommended_route_id for route in limited
    ):
        recommended = next(
            (route for route in unique if route.route_id == recommended_route_id),
            None,
        )
        if recommended is not None:
            limited[-1] = recommended
    return limited


def _extract_routes_from_context(
    context: dict[str, Any] | None,
) -> list[RouteRecommendation]:
    if not context:
        return []

    candidate: Any = context
    if isinstance(candidate, dict) and isinstance(candidate.get("data"), dict):
        candidate = candidate["data"]
    items = candidate.get("items") if isinstance(candidate, dict) else None
    if not isinstance(items, list):
        return []

    routes: list[RouteRecommendation] = []
    for item in items[:10]:
        try:
            routes.append(RouteRecommendation.model_validate(item))
        except Exception:
            continue
    return routes
