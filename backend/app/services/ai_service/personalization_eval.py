"""Offline evaluation for read-time personalisation.

The 12.9 review asks for an evaluation story (Hit@1 / NDCG@3 / 平均等待 /
多样性, on/off A-B).  Replaying production traffic needs the database, so this
module evaluates *episodes* instead: one episode is a historical query with the
candidates that were shown and the route the user actually picked.

Usage:

* `evaluate_episodes(episodes)` returns baseline (no personalisation) and
  personalised metrics for the same episodes, which is the A/B comparison;
* `backend/scripts/evaluate_personalization.py` reads a JSONL file of episodes.

The ranking maths is intentionally the same as production
(`apply_personalization`) so the offline number matches what users see.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable

from app.schemas.recommendation import RouteRecommendation
from app.services.ai_service.personalization import (
    UserProfile,
    apply_personalization,
    build_profile,
)


@dataclass(frozen=True, slots=True)
class Episode:
    user_id: int
    origin: str
    destination: str
    candidates: list[RouteRecommendation]
    selected_route_id: str
    history: list[dict[str, Any]]


def _baseline_ranking(routes: Iterable[RouteRecommendation]) -> list[RouteRecommendation]:
    return sorted(
        routes,
        key=lambda route: (route.experience_score, -route.predicted_eta_minutes),
        reverse=True,
    )


def hit_at_k(ranked_ids: list[str], target: str, k: int) -> float:
    return 1.0 if target in ranked_ids[:k] else 0.0


def ndcg_at_k(ranked_ids: list[str], target: str, k: int) -> float:
    if target not in ranked_ids[:k]:
        return 0.0
    position = ranked_ids.index(target) + 1
    return 1.0 / math.log2(position + 1)


def diversity_at_k(ranked: list[RouteRecommendation], k: int) -> float:
    top = ranked[:k]
    if not top:
        return 0.0
    signatures = {
        tuple(sorted(str(line_id) for line_id in route.line_ids)) for route in top
    }
    return len(signatures) / len(top)


def average_wait(ranked: list[RouteRecommendation]) -> float:
    if not ranked:
        return 0.0
    return float(ranked[0].predicted_eta_minutes)


def _metrics(
    episodes: list[Episode],
    ranker,
) -> dict[str, float]:
    hits_1 = 0.0
    hits_3 = 0.0
    ndcg = 0.0
    waits = 0.0
    diversity = 0.0
    counted = 0

    for episode in episodes:
        if not episode.candidates:
            continue
        ranked = ranker(episode)
        ranked_ids = [route.route_id for route in ranked]
        counted += 1
        hits_1 += hit_at_k(ranked_ids, episode.selected_route_id, 1)
        hits_3 += hit_at_k(ranked_ids, episode.selected_route_id, 3)
        ndcg += ndcg_at_k(ranked_ids, episode.selected_route_id, 3)
        waits += average_wait(ranked)
        diversity += diversity_at_k(ranked, 3)

    if not counted:
        return {
            "episodes": 0,
            "hit_at_1": 0.0,
            "hit_at_3": 0.0,
            "ndcg_at_3": 0.0,
            "average_wait_minutes": 0.0,
            "diversity_at_3": 0.0,
        }
    return {
        "episodes": counted,
        "hit_at_1": round(hits_1 / counted, 4),
        "hit_at_3": round(hits_3 / counted, 4),
        "ndcg_at_3": round(ndcg / counted, 4),
        "average_wait_minutes": round(waits / counted, 2),
        "diversity_at_3": round(diversity / counted, 4),
    }


def evaluate_episodes(episodes: list[Episode]) -> dict[str, Any]:
    """Return the A/B comparison: personalisation off vs on."""

    profiles: dict[int, UserProfile | None] = {}

    def profile_for(episode: Episode) -> UserProfile | None:
        if episode.user_id not in profiles:
            profiles[episode.user_id] = build_profile(episode.history)
        return profiles[episode.user_id]

    def baseline(episode: Episode) -> list[RouteRecommendation]:
        return _baseline_ranking(episode.candidates)

    def personalized(episode: Episode) -> list[RouteRecommendation]:
        ranked, _payload = apply_personalization(
            _baseline_ranking(episode.candidates),
            profile_for(episode),
            origin=episode.origin,
            destination=episode.destination,
        )
        return ranked

    baseline_metrics = _metrics(episodes, baseline)
    personalized_metrics = _metrics(episodes, personalized)

    deltas = {
        key: round(personalized_metrics[key] - baseline_metrics[key], 4)
        for key in ("hit_at_1", "hit_at_3", "ndcg_at_3", "average_wait_minutes", "diversity_at_3")
    }
    return {
        "baseline": baseline_metrics,
        "personalized": personalized_metrics,
        "delta": deltas,
        "profiles_built": sum(1 for profile in profiles.values() if profile is not None),
    }
