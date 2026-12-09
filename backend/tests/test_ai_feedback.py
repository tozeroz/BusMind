"""AI feedback storage and aggregation (no schema changes)."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.user import Base
from app.services.ai_feedback import (
    FEEDBACK_QUERY_TYPE,
    feedback_summary,
    record_feedback,
)


def _session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_record_and_summarize_feedback():
    db = _session()

    record_feedback(
        db,
        helpful=False,
        conversation_id="conv-1",
        question="为什么推荐这条",
        reason="答非所问",
        mode="explain",
    )
    record_feedback(db, helpful=True, conversation_id="conv-1", question="哪条最快")

    summary = feedback_summary(db)

    assert summary["total"] == 2
    assert summary["helpful"] == 1
    assert summary["unhelpful"] == 1
    assert summary["helpful_rate"] == 0.5
    assert summary["top_reasons"] == [{"reason": "答非所问", "count": 1}]


def test_feedback_rows_use_reserved_query_type():
    db = _session()
    result = record_feedback(db, helpful=True)

    from app.models.user import QueryHistory

    rows = db.query(QueryHistory).all()
    assert len(rows) == 1
    assert rows[0].query_type == FEEDBACK_QUERY_TYPE
    assert result["helpful"] is True


def test_summary_of_empty_store():
    db = _session()
    summary = feedback_summary(db)
    assert summary == {
        "total": 0,
        "helpful": 0,
        "unhelpful": 0,
        "helpful_rate": 0.0,
        "top_reasons": [],
    }
