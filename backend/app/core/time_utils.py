from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.intelligence_settings import settings


def now_local() -> datetime:
    try:
        return datetime.now(ZoneInfo(settings.timezone))
    except Exception:
        return datetime.now(timezone.utc)


def utc_now() -> datetime:
    """Return the current time as an aware UTC datetime."""

    return datetime.now(timezone.utc)


def utc_now_naive() -> datetime:
    """Return naive UTC, matching the MySQL ``DATETIME`` columns.

    Database timestamps are stored as naive UTC (``CURRENT_TIMESTAMP`` runs in
    the server's UTC timezone in this deployment).  Application writes must use
    the same convention so ``created_at`` and ``last_login_at`` stay comparable.
    """

    return utc_now().replace(tzinfo=None)


def ensure_local_datetime(value: datetime | None) -> datetime:
    if value is None:
        return now_local()
    if value.tzinfo is None:
        try:
            return value.replace(tzinfo=ZoneInfo(settings.timezone))
        except Exception:
            return value.replace(tzinfo=timezone.utc)
    return value


def to_display_datetime(value: datetime | None) -> datetime | None:
    """Convert a stored (naive UTC) timestamp to the display timezone.

    Returns an aware datetime so API responses include an explicit offset and
    browsers do not have to guess whether a timestamp is UTC or local.
    """

    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    try:
        return value.astimezone(ZoneInfo(settings.timezone))
    except Exception:
        return value.astimezone(timezone.utc)
