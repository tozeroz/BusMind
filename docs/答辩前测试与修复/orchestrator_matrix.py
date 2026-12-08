"""离线意图/槽位识别矩阵：不调用模型，不访问数据库。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.schemas.ai_travel import AiTravelRequest
from app.schemas.recommendation import (
    Preference,
    PredictedLoadSummary,
    RecommendType,
    RouteRecommendation,
)
from app.schemas.common import RouteSegment, StationSummary
from app.schemas.passenger_load import LoadLevel
from app.services.ai_service.orchestration import (
    ConversationSnapshot,
    RuleBasedTravelOrchestrator,
)

orch = RuleBasedTravelOrchestrator()
station = StationSummary(station_id=59009, station_name="Yishun Int",
                         latitude=1.43, longitude=103.83)
station2 = StationSummary(station_id=59049, station_name="Opp Khatib Stn",
                          latitude=1.42, longitude=103.83)
segment = RouteSegment(segment_order=1, line_id=854, line_name="Bus 854",
                       boarding_station_id=59009, alighting_station_id=59049,
                       ride_time_minutes=8.0)
route = RouteRecommendation(
    route_id="graph_(634,)_59009_59049_5", line_ids=[854], segments=[segment],
    boarding_station=station, alighting_station=station2,
    predicted_eta_minutes=0.8,
    predicted_load=PredictedLoadSummary(predicted_load_level=LoadLevel.SEATS_AVAILABLE,
                                        load_score=90),
    walk_time_minutes=4.0, ride_time_minutes=8.0, total_time_minutes=12.8,
    transfer_count=0, experience_score=85.2,
    recommend_types=[RecommendType.BEST_EXPERIENCE], reason="test",
)
snapshot = ConversationSnapshot(
    conversation_id="test-conversation",
    routes=[route, route.model_copy(update={"route_id": "r2"})],
    start_station_id=59009, end_station_id=59049,
    preference=Preference.COMFORT, selected_route_id=route.route_id,
)

cases: list[tuple[str, dict, ConversationSnapshot | None]] = [
    ("从站点59009到59049怎么走，想舒适一点", {}, None),
    ("从站点59009到59049，想舒适一点", {}, None),
    ("从59009到59049最快", {}, None),
    ("从站点59009到59049", {}, None),
    ("帮我找一条从59009到59049的路线", {}, None),
    ("去59049怎么走", {}, None),
    ("从站点59009怎么走", {}, None),
    ("下一班车多久到", {}, None),
    ("现在去教学楼怎么坐", {}, None),
    ("哪条最快", {"conversation_id": "test-conversation"}, snapshot),
    ("哪条不太挤", {"conversation_id": "test-conversation"}, snapshot),
    ("少走路", {"conversation_id": "test-conversation"}, snapshot),
    ("少换乘", {"conversation_id": "test-conversation"}, snapshot),
    ("为什么推荐这条", {"conversation_id": "test-conversation"}, snapshot),
    ("换一条", {"conversation_id": "test-conversation"}, snapshot),
    ("解释第2条", {"conversation_id": "test-conversation"}, snapshot),
    ("第2条怎么样", {"conversation_id": "test-conversation"}, snapshot),
    ("到站点59049", {"conversation_id": "test-conversation"}, snapshot),
    ("从站点59009到59049，不挤", {"start_station_id": 59009, "end_station_id": 59049}, None),
    ("从站点59009到59049，不挤", {"start_station_id": 59009, "end_station_id": 59049},
     ConversationSnapshot(conversation_id="c2", routes=[route], start_station_id=59009,
                          end_station_id=59049, preference=Preference.COMFORT)),
]

expected = [
    ("suggest", "recommend", "comfort", 59009, 59049),
    ("suggest", "recommend", "comfort", 59009, 59049),
    ("suggest", "recommend", "fastest", 59009, 59049),
    ("suggest", "recommend", "balanced", 59009, 59049),
    ("suggest", "recommend", "balanced", 59009, 59049),
    ("suggest", "recommend", "balanced", None, 59049),
    ("suggest", "recommend", "balanced", 59009, None),
    ("qa", "answer", "balanced", None, None),
    ("suggest", "answer", "balanced", None, None),
    ("suggest", "recommend", "fastest", 59009, 59049),
    ("suggest", "recommend", "comfort", 59009, 59049),
    ("suggest", "recommend", "less_walking", 59009, 59049),
    ("suggest", "recommend", "less_transfer", 59009, 59049),
    ("explain", "answer", "comfort", 59009, 59049),
    ("suggest", "alternative", "comfort", 59009, 59049),
    ("explain", "answer", "comfort", 59009, 59049),
    ("qa", "answer", "comfort", 59009, 59049),
    ("suggest", "recommend", "comfort", 59009, 59049),
    ("suggest", "recommend", "comfort", 59009, 59049),
    ("suggest", "recommend", "comfort", 59009, 59049),
]

rows = []
failures: list[str] = []
for (question, extra, snap), want in zip(cases, expected):
    request = AiTravelRequest(question=question, **extra)
    resolution = orch.resolve(request, snap)
    got = (
        resolution.mode.value,
        resolution.action,
        resolution.preference.value,
        resolution.start_station_id,
        resolution.end_station_id,
    )
    passed = got == want
    if not passed:
        failures.append(f"{question}: got={got} want={want}")
    rows.append({
        "question": question,
        "request_mode": request.mode.value if request.mode else None,
        "has_snapshot": snap is not None,
        "snapshot_routes": len(snap.routes) if snap else 0,
        "resolved_mode": resolution.mode.value,
        "action": resolution.action,
        "start_station_id": resolution.start_station_id,
        "end_station_id": resolution.end_station_id,
        "preference": resolution.preference.value,
        "route_id": resolution.route_id,
        "route_index": resolution.route_index,
        "expected": list(want),
        "passed": passed,
    })

print(json.dumps({"passed": not failures, "failures": failures},
                 ensure_ascii=False, indent=2))
Path(__file__).parent.joinpath("evidence/orchestrator-matrix.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
if failures:
    raise SystemExit(1)
