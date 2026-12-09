"""Tests for the offline personalisation evaluation."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from app.schemas.recommendation import RouteRecommendation
from app.services.ai_service.personalization_eval import (
    Episode,
    diversity_at_k,
    evaluate_episodes,
    hit_at_k,
    ndcg_at_k,
)


def _route(service_no: int, *, score: float, eta: float = 5.0) -> RouteRecommendation:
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


def test_ranking_metrics():
    ranked = ["a", "b", "c"]
    assert hit_at_k(ranked, "a", 1) == 1.0
    assert hit_at_k(ranked, "b", 1) == 0.0
    assert hit_at_k(ranked, "c", 3) == 1.0
    assert ndcg_at_k(ranked, "a", 3) == 1.0
    assert round(ndcg_at_k(ranked, "b", 3), 4) == round(1 / math.log2(3), 4)
    assert ndcg_at_k(ranked, "z", 3) == 0.0


def test_diversity_counts_distinct_line_sets():
    routes = [_route(852, score=90), _route(852, score=88), _route(854, score=80)]
    assert round(diversity_at_k(routes, 3), 4) == round(2 / 3, 4)


def test_personalization_improves_hit_rate_for_repeat_users():
    now = datetime.now(timezone.utc)
    history = [
        {
            "selected_route_id": 854,
            "origin_name": "起点站",
            "destination_name": "终点站",
            "created_at": now - timedelta(days=2),
        },
        {
            "selected_route_id": 854,
            "origin_name": "起点站",
            "destination_name": "终点站",
            "created_at": now - timedelta(days=5),
        },
    ]
    candidates = [_route(852, score=90.0, eta=6.0), _route(854, score=84.0, eta=3.0)]
    episode = Episode(
        user_id=7,
        origin="起点站",
        destination="终点站",
        candidates=candidates,
        selected_route_id=candidates[1].route_id,
        history=history,
    )

    report = evaluate_episodes([episode])

    assert report["baseline"]["hit_at_1"] == 0.0
    assert report["personalized"]["hit_at_1"] == 1.0
    assert report["personalized"]["ndcg_at_3"] == 1.0
    assert report["delta"]["hit_at_1"] == 1.0
    assert report["profiles_built"] == 1


def test_episodes_without_history_report_no_change():
    candidates = [_route(852, score=90.0), _route(854, score=80.0)]
    episode = Episode(
        user_id=8,
        origin="起点站",
        destination="终点站",
        candidates=candidates,
        selected_route_id=candidates[0].route_id,
        history=[],
    )

    report = evaluate_episodes([episode])

    assert report["baseline"] == report["personalized"] or report["delta"]["hit_at_1"] == 0.0
    assert report["profiles_built"] == 0
