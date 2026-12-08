"""Warm the running backend before a demo.

The transit-graph snapshot and recommendation cache live in the backend process,
so warming them from a separate Python process has no effect.  This script calls
the real HTTP API instead:

    uv run --no-sync python backend/scripts/warm_recommendation.py

It prints cold/warm timings and exits non-zero when the backend is unreachable.
"""

from __future__ import annotations

import argparse
import sys
import time

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8001"
# 59009 -> 59049 is the demo pair used by the acceptance documents.
DEFAULT_START_STATION = 59009
DEFAULT_END_STATION = 59049


def _recommend(base_url: str, start: int, end: int, preference: str) -> float:
    started = time.monotonic()
    response = httpx.post(
        f"{base_url}/api/v1/recommend-routes",
        json={
            "start_station_id": start,
            "end_station_id": end,
            "preference": preference,
        },
        timeout=120.0,
    )
    elapsed = time.monotonic() - started
    response.raise_for_status()
    body = response.json()
    if body.get("code") != 0:
        raise RuntimeError(f"recommend API returned code={body.get('code')}: {body.get('message')}")
    return round(elapsed, 2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--start-station-id", type=int, default=DEFAULT_START_STATION)
    parser.add_argument("--end-station-id", type=int, default=DEFAULT_END_STATION)
    parser.add_argument(
        "--preferences",
        default="balanced",
        help="Comma-separated preferences, e.g. balanced,comfort,fastest",
    )
    args = parser.parse_args()

    preferences = [item.strip() for item in args.preferences.split(",") if item.strip()]
    first_seconds: float | None = None
    for preference in preferences:
        cold = _recommend(
            args.base_url,
            args.start_station_id,
            args.end_station_id,
            preference,
        )
        if first_seconds is None:
            first_seconds = cold
        warm_times = [
            _recommend(args.base_url, args.start_station_id, args.end_station_id, preference)
            for _ in range(2)
        ]
        print(
            f"preference={preference} first_call={cold:.2f}s "
            f"warm_calls={warm_times}",
            flush=True,
        )

    print(
        f"warmup done (first_call={first_seconds:.2f}s); "
        "the backend now has a hot transit graph snapshot and recommendation cache.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # pragma: no cover - command-line diagnostics
        print(f"warmup failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
