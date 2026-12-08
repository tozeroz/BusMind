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
        "recommended_route_id": data.get("recommended_route_id"),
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

# 一致性判断：回答中第一个出现的线路名是否等于后端 recommended_route_id 的线路名
def mentioned_line(answer: str, routes: list[dict]) -> tuple[str | None, str | None]:
    if not answer or not routes:
        return None, None
    names = {name for route in routes for name in route.get("line_names", []) if name}
    best = None
    best_pos = len(answer) + 1
    for name in names:
        # Avoid treating "Bus 85" as a prefix match inside "Bus 852".
        pattern = re.compile(
            rf"(?<![0-9A-Za-z]){re.escape(name)}(?![0-9A-Za-z])"
        )
        match = pattern.search(answer)
        if match is not None and match.start() < best_pos:
            best, best_pos = name, match.start()
    top = (routes[0].get("line_names") or [None])[0]
    return best, top


failures: list[str] = []
for call in out["calls"]:
    routes = call.get("routes") or []
    recommended_id = call.get("recommended_route_id")
    recommended = next(
        (route for route in routes if route.get("route_id") == recommended_id),
        None,
    )
    mentioned, top = mentioned_line(call.get("answer") or "", routes)
    call["recommended_route_first_line"] = (
        (recommended.get("line_names") or [None])[0] if recommended else None
    )
    call["answer_first_line"] = mentioned
    call["top_route_first_line"] = top
    call["answer_matches_top_route"] = (mentioned is not None and mentioned == top)
    if call.get("status") != "completed":
        failures.append(f"{call['name']}: status={call.get('status')}")
    if recommended is None:
        failures.append(f"{call['name']}: recommended_route_id 不在 related_routes 中")
    if not call["answer_matches_top_route"]:
        failures.append(
            f"{call['name']}: 回答首个线路 {mentioned!r} != 卡片 {top!r}"
        )
    if len(routes) > 6:
        failures.append(f"{call['name']}: related_routes 超过 6 条")
    if call["name"] == "suggest_comfort" and not routes:
        failures.append("suggest_comfort: 没有返回候选路线")

suggest = next((call for call in out["calls"] if call["name"] == "suggest_comfort"), None)
alternative = next((call for call in out["calls"] if call["name"] == "alternative"), None)
if suggest and alternative:
    alt_routes = alternative.get("routes") or []
    if alt_routes and alt_routes[0].get("route_id") == suggest.get("recommended_route_id"):
        failures.append("alternative: 换一条仍返回同一条路线")
    for route in alt_routes:
        eta = route.get("predicted_eta_minutes")
        if isinstance(eta, (int, float)) and eta > 20:
            failures.append(
                f"alternative: 备选 {route.get('route_id')} 等车 {eta} 分钟过长"
            )

out["failures"] = failures
out["passed"] = not failures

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

print(json.dumps({"passed": out["passed"], "failures": failures}, ensure_ascii=False))
if failures:
    raise SystemExit(1)
