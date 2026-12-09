"""Conversation snapshot persistence (no database schema change)."""

from __future__ import annotations

from app.schemas.recommendation import Preference, RouteRecommendation
from app.services.ai_service.orchestration import ConversationSnapshot, ConversationStore


def _route() -> RouteRecommendation:
    return RouteRecommendation.model_validate(
        {
            "route_id": "route_persist_1",
            "line_ids": [852],
            "segments": [
                {
                    "segment_order": 1,
                    "line_id": 852,
                    "line_name": "Bus 852",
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
            "predicted_eta_minutes": 5.0,
            "predicted_load": {
                "predicted_load_level": "seats_available",
                "predicted_load_rate": 0.35,
                "load_score": 90,
            },
            "walk_time_minutes": 4.0,
            "ride_time_minutes": 8.0,
            "total_time_minutes": 17.0,
            "transfer_count": 0,
            "experience_score": 86.0,
            "recommend_types": [],
            "reason": "测试路线",
        }
    )


def _snapshot() -> ConversationSnapshot:
    return ConversationSnapshot(
        conversation_id="conv_persist_1",
        routes=[_route()],
        start_station_id=1,
        end_station_id=2,
        preference=Preference.COMFORT,
        selected_route_id="route_persist_1",
        alternative_history=["route_old"],
    )


def test_store_persists_and_reloads(tmp_path):
    path = tmp_path / "conversations.json"
    store = ConversationStore(persist_path=path)
    store.save(_snapshot())

    assert path.exists()

    reloaded = ConversationStore(persist_path=path)
    restored = reloaded.get("conv_persist_1")

    assert restored is not None
    assert restored.start_station_id == 1
    assert restored.end_station_id == 2
    assert restored.preference == Preference.COMFORT
    assert restored.selected_route_id == "route_persist_1"
    assert restored.alternative_history == ["route_old"]
    assert restored.routes[0].route_id == "route_persist_1"
    assert restored.routes[0].segments[0].line_name == "Bus 852"


def test_corrupt_snapshot_falls_back_to_empty_store(tmp_path):
    path = tmp_path / "conversations.json"
    path.write_text("{not valid json", encoding="utf-8")

    store = ConversationStore(persist_path=path)

    assert store.get("anything") is None


def test_memory_only_store_never_writes_files(tmp_path):
    store = ConversationStore()
    store.save(_snapshot())

    assert list(tmp_path.iterdir()) == []
    assert store.get("conv_persist_1") is not None


def test_lru_limit_still_applies_with_persistence(tmp_path):
    path = tmp_path / "conversations.json"
    store = ConversationStore(max_conversations=2, persist_path=path)

    for index in range(3):
        snapshot = _snapshot()
        snapshot.conversation_id = f"conv_{index}"
        store.save(snapshot)

    reloaded = ConversationStore(max_conversations=2, persist_path=path)
    assert reloaded.get("conv_0") is None
    assert reloaded.get("conv_2") is not None
