"""AI answer feedback (有帮助 / 没帮助) stored without schema changes.

`user_query_history` already exists and is used for personalisation; feedback
rows are written with a reserved ``query_type`` so they never leak into the
personalisation aggregator or the "我的查询历史" list.

Why not a new table: the 12.9 review forbids schema changes before the
defence.  When a dedicated analytics store lands, only this module changes.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from sqlalchemy.orm import Session

from app.models.user import QueryHistory

FEEDBACK_QUERY_TYPE = "__ai_feedback__"


def record_feedback(
    db: Session,
    *,
    helpful: bool,
    conversation_id: str | None = None,
    question: str | None = None,
    reason: str | None = None,
    mode: str | None = None,
    user_id: int | None = None,
) -> dict[str, Any]:
    """Store one feedback row; returns a small confirmation payload."""

    meta = json.dumps(
        {
            "conversation_id": conversation_id,
            "helpful": bool(helpful),
            "mode": mode,
        },
        ensure_ascii=False,
    )
    record = QueryHistory(
        user_id=user_id,
        query_type=FEEDBACK_QUERY_TYPE,
        query_content=(reason or "")[:1000] or None,
        result_summary=meta,
        origin_name=(question or "")[:100] or None,
        selected_route_id=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {
        "feedback_id": int(record.history_id),
        "helpful": bool(helpful),
        "conversation_id": conversation_id,
        "mode": mode,
    }


def _parse_meta(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def feedback_summary(db: Session, *, limit_reasons: int = 5) -> dict[str, Any]:
    """Aggregate feedback for the admin dashboard."""

    rows = (
        db.query(QueryHistory.query_content, QueryHistory.result_summary)
        .filter(QueryHistory.query_type == FEEDBACK_QUERY_TYPE)
        .all()
    )
    helpful = 0
    unhelpful = 0
    reasons: Counter[str] = Counter()
    for reason, meta_text in rows:
        meta = _parse_meta(meta_text)
        if bool(meta.get("helpful")):
            helpful += 1
        else:
            unhelpful += 1
            if reason:
                reasons[str(reason)] += 1

    total = helpful + unhelpful
    return {
        "total": total,
        "helpful": helpful,
        "unhelpful": unhelpful,
        "helpful_rate": round(helpful / total, 4) if total else 0.0,
        "top_reasons": [
            {"reason": reason, "count": count}
            for reason, count in reasons.most_common(limit_reasons)
        ],
    }
