"""Read-time personalisation for route ranking.

Design constraints from the 12.9 review:

* facts still come from ``RecommendationService``; personalisation only reranks;
* no database migration: read ``user_query_history`` (already exists) and
  aggregate in memory, cached for a few minutes;
* the influence is capped (±: here +8 score points) so users do not get stuck
  in a narrowing filter bubble;
* without history the ranking is untouched and the response says so;
* anonymous requests never enable personalisation.

History rows store ``selected_route_id`` as the numeric line id the user picked,
so affinity is computed per line and then mapped onto candidate routes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

from app.schemas.recommendation import RouteRecommendation

PROFILE_VERSION = "v1"
HALF_LIFE_DAYS = 30.0
MAX_SCORE_BOOST = 8.0
OD_BONUS = 1.5


@dataclass(frozen=True, slots=True)
class UserProfile:
    line_weights: dict[str, float]
    od_line_weights: dict[tuple[str, str, str], float]
    line_counts: dict[str, int]
    od_line_counts: dict[tuple[str, str, str], int]
    sample_size: int


def _key(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _od_key(origin: str | None, destination: str | None) -> tuple[str, str]:
    return ((origin or "").strip().casefold(), (destination or "").strip().casefold())


def build_profile(
    records: Iterable[dict[str, Any]] | None,
    *,
    now: datetime | None = None,
) -> UserProfile | None:
    """Aggregate history rows into a profile; ``None`` when there is nothing."""

    reference = now or datetime.now(timezone.utc)
    line_weights: dict[str, float] = {}
    od_line_weights: dict[tuple[str, str, str], float] = {}
    line_counts: dict[str, int] = {}
    od_line_counts: dict[tuple[str, str, str], int] = {}
    sample_size = 0

    for record in records or []:
        line_key = _key(record.get("selected_route_id"))
        if not line_key:
            continue

        created_at = record.get("created_at")
        days = 0.0
        if isinstance(created_at, datetime):
            moment = created_at
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            days = max(0.0, (reference - moment).total_seconds() / 86400.0)
        decay = math.exp(-days / HALF_LIFE_DAYS)

        line_weights[line_key] = line_weights.get(line_key, 0.0) + decay
        line_counts[line_key] = line_counts.get(line_key, 0) + 1

        origin, destination = _od_key(
            record.get("origin_name"), record.get("destination_name")
        )
        if origin or destination:
            od_key = (origin, destination, line_key)
            od_line_weights[od_key] = od_line_weights.get(od_key, 0.0) + decay * OD_BONUS
            od_line_counts[od_key] = od_line_counts.get(od_key, 0) + 1

        sample_size += 1

    if not line_weights:
        return None
    return UserProfile(
        line_weights=line_weights,
        od_line_weights=od_line_weights,
        line_counts=line_counts,
        od_line_counts=od_line_counts,
        sample_size=sample_size,
    )


def apply_personalization(
    routes: list[RouteRecommendation],
    profile: UserProfile | None,
    *,
    origin: str | None = None,
    destination: str | None = None,
) -> tuple[list[RouteRecommendation], dict[str, Any]]:
    """Rerank candidate routes; returns ``(routes, personalization_payload)``."""

    payload: dict[str, Any] = {"applied": False, "profile_version": PROFILE_VERSION}
    if not routes or profile is None:
        return list(routes), payload

    od_key = _od_key(origin, destination)
    weights: list[float] = []
    for route in routes:
        weight = 0.0
        for line_id in route.line_ids:
            line_key = _key(line_id)
            weight += profile.line_weights.get(line_key, 0.0)
            if od_key[0] or od_key[1]:
                weight += profile.od_line_weights.get(
                    (od_key[0], od_key[1], line_key), 0.0
                )
        weights.append(weight)

    maximum = max(weights) if weights else 0.0
    if maximum <= 0:
        return list(routes), payload

    scored = list(zip(routes, weights))
    scored.sort(
        key=lambda item: item[0].experience_score + MAX_SCORE_BOOST * (item[1] / maximum),
        reverse=True,
    )
    reranked = [route for route, _ in scored]
    top = reranked[0]

    reasons: list[str] = []
    for line_id in top.line_ids:
        line_key = _key(line_id)
        od_count = profile.od_line_counts.get((od_key[0], od_key[1], line_key), 0)
        if od_count:
            reasons.append(f"你过去 {od_count} 次在相似起终点选择了这条线路")
            break
    if not reasons:
        for line_id in top.line_ids:
            count = profile.line_counts.get(_key(line_id), 0)
            if count:
                reasons.append(f"你过去 {count} 次选择过这条线路")
                break

    payload = {
        "applied": True,
        "profile_version": PROFILE_VERSION,
        "sample_size": profile.sample_size,
        "reasons": reasons,
    }
    return reranked, payload
