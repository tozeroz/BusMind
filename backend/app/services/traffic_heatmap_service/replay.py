"""Explicit, opt-in replay of a preserved official road-speed capture.

The file is selected by the local launcher, never by an untrusted API path.
Its original timestamp is retained; replay data is never labelled realtime.
"""
from functools import lru_cache
import json
import os
from pathlib import Path


@lru_cache(maxsize=2)
def _read(path: str, modified_ns: int) -> dict:
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    if document.get("source") != "LTA/TrafficSpeedBands" or not document.get("observed_at"):
        raise ValueError("Invalid traffic replay provenance")
    return document


def load_replay() -> dict | None:
    configured = os.environ.get("BUSMIND_TRAFFIC_REPLAY_FILE", "").strip()
    if not configured:
        return None
    path = Path(configured).resolve(strict=True)
    return _read(str(path), path.stat().st_mtime_ns)
