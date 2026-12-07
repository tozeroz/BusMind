"""真实接口耗时/体积测量：地图首屏数据与推荐热/冷路径。"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

EVIDENCE = Path(__file__).parent / "evidence"
client = httpx.Client(base_url="http://127.0.0.1:8001", timeout=300.0)
line_ids = ",".join(str(i) for i in range(1, 806))
checks = [
    ("map_stations", "GET", "/api/v1/map/stations", None, None),
    ("map_lines", "GET", "/api/v1/map/lines", None, None),
    ("road_segments_all_ids", "GET", "/api/v1/map/road-segments", None, {"line_ids": line_ids}),
    ("road_segments_no_filter", "GET", "/api/v1/map/road-segments", None, None),
    ("history_flow_hour", "GET", "/api/v1/history/passenger-flow", None, {"granularity": "hour"}),
]
rows = []
for name, method, path, body, params in checks:
    started = time.monotonic()
    response = client.request(method, path, json=body, params=params)
    elapsed = round(time.monotonic() - started, 2)
    rows.append({
        "name": name, "http": response.status_code, "seconds": elapsed,
        "bytes_decompressed": len(response.content),
        "encoded_bytes": response.headers.get("content-length"),
        "content_encoding": response.headers.get("content-encoding"),
    })
    print(rows[-1], flush=True)

# 推荐热路径（当前已有缓存）
for pref in ("balanced", "comfort", "fastest"):
    times = []
    for _ in range(3):
        started = time.monotonic()
        r = client.post("/api/v1/recommend-routes", json={
            "start_station_id": 59009, "end_station_id": 59049, "preference": pref})
        times.append(round(time.monotonic() - started, 2))
    rows.append({"name": f"recommend_{pref}_warm", "times": times,
                 "items": len((r.json().get("data") or {}).get("items") or [])})
    print(rows[-1], flush=True)

(EVIDENCE / "perf.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
