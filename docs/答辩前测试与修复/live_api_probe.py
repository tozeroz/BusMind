"""BusMind 真实 HTTP 只读联调探针。

- 只调用读接口和只读业务接口（推荐、AI 问答、登录失败校验）；
- 不写数据库、不刷新 LTA、不注册用户、不发送邮件；
- 不打印任何密钥，仅记录状态码、耗时、字段与业务摘要；
- 结果写入 evidence/live-api.json。

用法： .venv\\Scripts\\python.exe docs\\答辩前测试与修复\\live_api_probe.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

BASE = "http://127.0.0.1:8001"
EVIDENCE = Path(__file__).parent / "evidence"
EVIDENCE.mkdir(exist_ok=True)

client = httpx.Client(base_url=BASE, timeout=180.0)
records: list[dict[str, Any]] = []
recommendation_cache: dict[str, Any] = {}


def summarize(data: Any) -> dict[str, Any]:
    if isinstance(data, dict):
        out: dict[str, Any] = {"keys": sorted(data.keys())}
        for key in ("total", "status", "mode", "fallback", "missing_fields", "used_tools",
                    "conversation_id", "preference", "generated_at"):
            if key in data:
                value = data[key]
                out[key] = value[:300] if isinstance(value, str) else value
        for key in ("stations", "lines", "vehicles", "items", "arrivals", "routes",
                    "related_routes", "favorites", "histories"):
            if isinstance(data.get(key), list):
                out[f"{key}_count"] = len(data[key])
        return out
    if isinstance(data, list):
        return {"list_count": len(data)}
    return {"type": type(data).__name__}


def call(name: str, method: str, path: str, *, json_body: Any = None,
         params: Any = None, headers: dict[str, str] | None = None,
         expect_http: int | None = None, note: str = "") -> dict[str, Any]:
    started = time.monotonic()
    record: dict[str, Any] = {"name": name, "method": method, "path": path, "note": note}
    try:
        response = client.request(method, path, json=json_body, params=params, headers=headers)
        elapsed = round(time.monotonic() - started, 2)
        record.update({"http": response.status_code, "seconds": elapsed,
                       "bytes": len(response.content)})
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if isinstance(payload, dict):
            record["code"] = payload.get("code")
            record["message"] = str(payload.get("message"))[:200]
            record["data"] = summarize(payload.get("data"))
            if isinstance(payload.get("detail"), dict):
                record["detail_code"] = payload["detail"].get("code")
                record["detail_message"] = str(payload["detail"].get("message"))[:200]
            elif payload.get("detail") is not None:
                record["detail"] = str(payload["detail"])[:200]
        else:
            record["raw"] = str(payload)[:200]
        record["ok"] = (expect_http is None and response.status_code < 400) or response.status_code == expect_http
        record["expected_http"] = expect_http
        if name.startswith("rec_"):
            record["route_ids"] = [item.get("route_id") for item in (payload or {}).get("data", {}).get("items", [])][:8]
            recommendation_cache["last"] = payload
    except Exception as exc:  # noqa: BLE001
        record.update({"error_type": type(exc).__name__, "error": str(exc)[:300],
                       "seconds": round(time.monotonic() - started, 2), "ok": False})
    records.append(record)
    mark = "PASS" if record.get("ok") else "FAIL"
    print(f"[{mark}] {name}: HTTP {record.get('http')} code={record.get('code')} "
          f"{record.get('seconds')}s {record.get('error_type', '')}", flush=True)
    return record


# ---------- 健康与基础查询 ----------
call("health_root", "GET", "/")
call("health_v1", "GET", "/api/v1/")
stations = call("stations_limit5", "GET", "/api/v1/stations", params={"page": 1, "limit": 5})
lines = call("lines_limit5", "GET", "/api/v1/lines", params={"page": 1, "limit": 5})
call("stations_nearby_post", "POST", "/api/v1/stations/nearby",
     json_body={"latitude": 1.3503, "longitude": 103.8612, "radius_km": 1.0, "limit": 5})
call("stations_coordinates_all", "GET", "/api/v1/stations/coordinates/all")
call("locations_search", "GET", "/api/v1/locations/search", params={"keyword": "Braddell", "limit": 5})
call("locations_nearby", "GET", "/api/v1/locations/nearby",
     params={"latitude": 1.3503, "longitude": 103.8612, "radius_km": 1.0})
call("location_legacy_nearby", "GET", "/api/v1/location/nearby",
     params={"latitude": 1.3503, "longitude": 103.8612, "radius_km": 1.0})
call("map_stations", "GET", "/api/v1/map/stations")
call("map_stations_by_line", "GET", "/api/v1/map/stations", params={"line_id": 1})
call("map_lines", "GET", "/api/v1/map/lines")
call("map_road_segments_bbox", "GET", "/api/v1/map/road-segments",
     params={"bbox": "103.80,1.30,103.90,1.40"})
call("map_heatmap_missing_filter", "GET", "/api/v1/map/traffic-heatmap", expect_http=400,
     note="缺少 line_id/segment_id 应为 400")
call("map_heatmap_line", "GET", "/api/v1/map/traffic-heatmap", params={"line_id": 1})
call("vehicles_realtime", "GET", "/api/v1/vehicles/realtime", params={"limit": 5})
call("history_flow_hour", "GET", "/api/v1/history/passenger-flow", params={"granularity": "hour"})
call("history_flow_bad_granularity", "GET", "/api/v1/history/passenger-flow",
     params={"granularity": "minute"}, expect_http=422)
call("history_eta_line", "GET", "/api/v1/history/eta/line/1")
call("history_load_line", "GET", "/api/v1/history/load/line/1")
call("history_predictions", "GET", "/api/v1/history/predictions")

# 具体站点/线路详情（从上面的返回里取）
station_id = None
line_id = None
try:
    station_id = recommendation_cache.get("stations_first")
except Exception:
    pass
station_payload = None
try:
    station_payload = records[2]
except IndexError:
    pass

# ---------- 鉴权与表单校验 ----------
call("auth_me_no_token", "GET", "/api/v1/users/me", expect_http=401,
     note="无 token 应 401")
call("auth_login_bad_credentials", "POST", "/api/v1/users/login",
     json_body={"username": "__no_such_user__", "password": "wrong-password"},
     expect_http=400, note="不存在账号应返回业务错误而不是 500")
call("auth_register_password_mismatch", "POST", "/api/v1/users/register",
     json_body={"username": "testabc", "password": "password123",
                "password_confirm": "password456", "email": "test@example.com",
                "verification_code": "123456"}, expect_http=422)
call("auth_email_code_invalid_email", "POST", "/api/v1/users/register/email-code",
     json_body={"email": "not-an-email"}, expect_http=422)
call("users_me_patch_no_token", "PATCH", "/api/v1/users/me",
     json_body={"nickname": "x"}, expect_http=401)

# ---------- 推荐接口 ----------
REC_PAIR = {"start_station_id": 59009, "end_station_id": 59049}
for pref in ("balanced", "fastest", "comfort", "less_walking", "less_transfer", "low_load"):
    call(f"rec_{pref}", "POST", "/api/v1/recommend-routes",
         json_body={**REC_PAIR, "preference": pref})
call("rec_coordinates", "POST", "/api/v1/recommend-routes",
     json_body={"origin_longitude": 103.8611675, "origin_latitude": 1.350294,
                "destination_longitude": 103.84, "destination_latitude": 1.34,
                "preference": "balanced"})
call("rec_missing_locations", "POST", "/api/v1/recommend-routes",
     json_body={"preference": "balanced"}, expect_http=422)
call("rec_same_station", "POST", "/api/v1/recommend-routes",
     json_body={"start_station_id": 59009, "end_station_id": 59009},
     note="起终点相同应返回空候选而不是 500")
call("rec_unknown_station", "POST", "/api/v1/recommend-routes",
     json_body={"start_station_id": 999999, "end_station_id": 59049},
     note="不存在的站点应结构化错误而不是 500")
call("rec_invalid_preference", "POST", "/api/v1/recommend-routes",
     json_body={**REC_PAIR, "preference": "bad"}, expect_http=422)

# ---------- CORS ----------
call("cors_preflight", "OPTIONS", "/api/v1/recommend-routes",
     headers={"Origin": "http://127.0.0.1:5173",
              "Access-Control-Request-Method": "POST",
              "Access-Control-Request-Headers": "content-type"},
     note="直连后端时的跨域预检；开发环境经 Vite 同源代理")

# ---------- AI 助手真实链路 ----------
def ai(name: str, body: dict[str, Any], expect_http: int | None = None) -> dict[str, Any]:
    record = call(name, "POST", "/api/v1/ai/travel", json_body=body, expect_http=expect_http)
    payload = getattr(record, "_payload", None)
    return record


def ai_call(name: str, body: dict[str, Any], expect_http: int | None = None) -> dict[str, Any]:
    started = time.monotonic()
    record: dict[str, Any] = {"name": name, "method": "POST", "path": "/api/v1/ai/travel"}
    try:
        response = client.post("/api/v1/ai/travel", json=body)
        data = response.json().get("data") if response.status_code < 400 else None
        record.update({"http": response.status_code,
                       "seconds": round(time.monotonic() - started, 2),
                       "code": response.json().get("code") if response.content else None,
                       "mode": (data or {}).get("mode"),
                       "status": (data or {}).get("status"),
                       "fallback": (data or {}).get("fallback"),
                       "missing_fields": (data or {}).get("missing_fields"),
                       "used_tools": (data or {}).get("used_tools"),
                       "conversation_id": (data or {}).get("conversation_id"),
                       "resolved_slots": (data or {}).get("resolved_slots"),
                       "route_count": len((data or {}).get("related_routes") or []),
                       "route_ids": [r.get("route_id") for r in ((data or {}).get("related_routes") or [])][:8],
                       "answer": ((data or {}).get("answer") or "")[:400],
                       "reminders": (data or {}).get("reminders"),
                       "ok": (expect_http is None and response.status_code < 400)
                             or response.status_code == expect_http,
                       "expected_http": expect_http})
        if data:
            recommendation_cache["ai_last"] = data
    except Exception as exc:  # noqa: BLE001
        record.update({"error_type": type(exc).__name__, "error": str(exc)[:300],
                       "seconds": round(time.monotonic() - started, 2), "ok": False})
    records.append(record)
    mark = "PASS" if record.get("ok") else "FAIL"
    print(f"[{mark}] {name}: HTTP {record.get('http')} status={record.get('status')} "
          f"mode={record.get('mode')} routes={record.get('route_count')} "
          f"fallback={record.get('fallback')} {record.get('seconds')}s", flush=True)
    return record


a1 = ai_call("ai_1_suggest_first", {"question": "从站点59009到59049怎么走，想舒适一点"})
conv = a1.get("conversation_id")
if conv:
    ai_call("ai_2_explain_followup", {"question": "为什么推荐这条路线？", "conversation_id": conv})
    ai_call("ai_3_alternative_followup", {"question": "换一条", "conversation_id": conv})
    ai_call("ai_4_qa_followup", {"question": "下一班车多久到？", "conversation_id": conv})

a5 = ai_call("ai_5_clarify_start_only", {"question": "从站点59009怎么走"})
if a5.get("conversation_id"):
    ai_call("ai_6_clarify_continue", {"question": "到站点59049", "conversation_id": a5["conversation_id"]})

ai_call("ai_7_qa_no_context", {"question": "下一班车多久到？"})
ai_call("ai_8_explicit_qa", {"mode": "qa", "question": "高峰期出行有什么建议？"})
ai_call("ai_9_two_stations_no_intent", {"question": "从站点59009到59049"})
ai_call("ai_10_suggest_missing_stations", {"mode": "suggest", "question": "帮我推荐路线"})
ai_call("ai_11_alternative_cold", {"question": "换一条"})
ai_call("ai_12_invalid_mode", {"mode": "nonsense", "question": "x"}, expect_http=422)
ai_call("ai_13_low_load_alias", {"question": "从站点59009到59049怎么走",
                                 "preference": "low_load"})
ai_call("ai_14_explain_mismatch",
        {"mode": "explain", "question": "为什么推荐这条？", "route_id": "route-does-not-exist",
         "context": {"items": (recommendation_cache.get("last") or {}).get("data", {}).get("items", [])}})

# explain 使用真实推荐上下文（不再重复推荐）
items = (recommendation_cache.get("last") or {}).get("data", {}).get("items", [])
if items:
    ai_call("ai_15_explain_with_context",
            {"mode": "explain", "question": "为什么推荐这条路线？",
             "route_id": items[0].get("route_id"), "context": {"items": items}})

# ---------- 输出 ----------
summary = {
    "base": BASE,
    "generated_at_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "total": len(records),
    "passed": sum(1 for r in records if r.get("ok")),
    "failed": [r["name"] for r in records if not r.get("ok")],
    "records": records,
}
(EVIDENCE / "live-api.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(f"\nTOTAL {summary['total']} PASS {summary['passed']} FAIL {len(summary['failed'])}")
print("FAILED:", summary["failed"])
