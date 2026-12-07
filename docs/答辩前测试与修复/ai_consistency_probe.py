"""AI 推荐一致性与多轮行为探针（真实接口，少量模型调用）。

输出 evidence/ai-consistency.json，不打印密钥。
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8001"
EVIDENCE = Path(__file__).parent / "evidence"
client = httpx.Client(base_url=BASE, timeout=180.0)


def route_brief(route: dict) -> dict:
    return {
        "route_id": route.get("route_id"),
        "line_names": [s.get("line_name") for s in route.get("segments", [])],
        "experience_score": route.get("experience_score"),
        "predicted_eta_minutes": route.get("predicted_eta_minutes"),
        "predicted_load_level": (route.get("predicted_load") or {}).get("predicted_load_level"),
        "predicted_load_rate": (route.get("predicted_load") or {}).get("predicted_load_rate"),
        "walk_time_minutes": route.get("walk_time_minutes"),
        "transfer_count": route.get("transfer_count"),
        "total_time_minutes": route.get("total_time_minutes"),
        "recommend_types": route.get("recommend_types"),
        "reason": route.get("reason"),
    }


def ai(name: str, body: dict) -> dict:
    started = time.monotonic()
    response = client.post("/api/v1/ai/travel", json=body)
    payload = response.json()
    data = payload.get("data") or {}
    record = {
        "name": name,
        "http": response.status_code,
        "seconds": round(time.monotonic() - started, 2),
        "status": data.get("status"),
        "mode": data.get("mode"),
        "fallback": data.get("fallback"),
        "resolved_slots": data.get("resolved_slots"),
        "conversation_id": data.get("conversation_id"),
        "answer": data.get("answer"),
        "reminders": data.get("reminders"),
        "routes": [route_brief(item) for item in (data.get("related_routes") or [])],
    }
    print(f"[{name}] {record['status']} {record['seconds']}s "
          f"routes={len(record['routes'])}", flush=True)
    return record


out: dict = {"generated_at_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "calls": []}

first = ai("suggest_comfort", {"question": "从站点59009到59049怎么走，想舒适一点"})
out["calls"].append(first)
conv = first["conversation_id"]
if conv:
    explain = ai("explain_after_comfort", {"question": "为什么推荐这条路线？", "conversation_id": conv})
    out["calls"].append(explain)
    nxt = ai("alternative", {"question": "换一条", "conversation_id": conv})
    out["calls"].append(nxt)

# 一致性判断：回答中第一个出现的线路名是否等于关联路线第一条的线路名
def mentioned_line(answer: str, routes: list[dict]) -> tuple[str | None, str | None]:
    if not answer or not routes:
        return None, None
    names = {name for route in routes for name in route.get("line_names", []) if name}
    best = None
    best_pos = len(answer) + 1
    for name in names:
        pos = answer.find(name)
        if pos != -1 and pos < best_pos:
            best, best_pos = name, pos
    top = (routes[0].get("line_names") or [None])[0]
    return best, top


for call in out["calls"]:
    mentioned, top = mentioned_line(call.get("answer") or "", call.get("routes") or [])
    call["answer_first_line"] = mentioned
    call["top_route_first_line"] = top
    call["answer_matches_top_route"] = (mentioned is not None and mentioned == top)

# 推荐接口重复调用的耗时（观察冷/热与耗时波动）
timings = []
for i in range(3):
    started = time.monotonic()
    response = client.post("/api/v1/recommend-routes", json={
        "start_station_id": 59009, "end_station_id": 59049, "preference": "balanced"})
    timings.append({"round": i + 1, "http": response.status_code,
                    "seconds": round(time.monotonic() - started, 2),
                    "items": len((response.json().get("data") or {}).get("items") or [])})
out["recommendation_timings"] = timings
print("timings", timings)

(EVIDENCE / "ai-consistency.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
