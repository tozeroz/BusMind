"""补充真实接口：ETA/客载/步行/体验/线路详情/历史/热力 POST（只读）。"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

EVIDENCE = Path(__file__).parent / "evidence"
client = httpx.Client(base_url="http://127.0.0.1:8001", timeout=60.0)
rows: list[dict] = []


def call(name: str, method: str, path: str, *, json_body=None, params=None) -> dict:
    started = time.monotonic()
    try:
        r = client.request(method, path, json=json_body, params=params)
        payload = r.json()
        data = payload.get("data")
        row = {
            "name": name, "method": method, "path": path, "http": r.status_code,
            "seconds": round(time.monotonic() - started, 2),
            "code": payload.get("code"), "message": str(payload.get("message"))[:160],
            "data_keys": list(data)[:20] if isinstance(data, dict) else type(data).__name__,
        }
        if isinstance(data, dict):
            for key in ("items", "stations", "lines", "vehicles", "traffic_segments",
                        "route_segments", "arrivals", "histories", "favorites"):
                if isinstance(data.get(key), list):
                    row[f"{key}_count"] = len(data[key])
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False)[:500], flush=True)
        return row
    except Exception as exc:  # noqa: BLE001
        row = {"name": name, "http": None, "error_type": type(exc).__name__,
               "error": str(exc)[:200]}
        rows.append(row)
        print(row, flush=True)
        return row


vehicles = call("vehicles_realtime_5", "GET", "/api/v1/vehicles/realtime", params={"limit": 5})
vehicle_list = (client.get("/api/v1/vehicles/realtime", params={"limit": 20}).json()
                .get("data", {}).get("vehicles", []))
vehicle = next((v for v in vehicle_list if v.get("line_id") and (v.get("next_station_id") or v.get("current_station_id"))), None)
print("picked vehicle", vehicle and {k: vehicle.get(k) for k in ("vehicle_id", "line_id", "current_station_id", "next_station_id")})

if vehicle:
    vid = vehicle["vehicle_id"]
    lid = vehicle["line_id"]
    sid = vehicle.get("next_station_id") or vehicle.get("current_station_id")
    call("vehicle_detail", "GET", f"/api/v1/vehicles/{vid}")
    call("vehicles_by_line", "GET", f"/api/v1/vehicles/line/{lid}")
    call("eta", "GET", "/api/v1/eta", params={
        "vehicle_id": vid, "target_station_id": sid, "line_id": lid})
    call("passenger_load_prediction", "POST", "/api/v1/passenger-load-prediction", json_body={
        "line_id": lid, "station_id": sid, "vehicle_id": vid,
        "capacity": vehicle.get("capacity") or 80,
        "current_onboard_count": vehicle.get("onboard_count") or 20})
    call("realtime_passenger_load", "POST", "/api/v1/realtime-passenger-load", json_body={
        "line_id": lid, "station_id": sid, "vehicle_id": vid,
        "capacity": vehicle.get("capacity") or 80,
        "current_onboard_count": vehicle.get("onboard_count") or 20})
    call("history_eta_vehicle", "GET", f"/api/v1/history/eta/{vid}/{sid}")
    call("history_load_line", "GET", f"/api/v1/history/load/{lid}")
    call("history_load_line_compat", "GET", f"/api/v1/history/load/line/{lid}")

# 线路详情 + 站序 + 站点经过线路
lines = client.get("/api/v1/lines", params={"page": 1, "limit": 5}).json().get("data", {}).get("lines", [])
line_id = lines[0]["line_id"] if lines else 1
call("line_detail", "GET", f"/api/v1/lines/{line_id}")
stations_resp = call("line_stations", "GET", f"/api/v1/lines/{line_id}/stations")
stations = (client.get(f"/api/v1/lines/{line_id}/stations").json().get("data") or {}).get("stations", [])
station = stations[0] if stations else None
if station:
    sid = station.get("station_id") or station.get("id")
    call("station_detail", "GET", f"/api/v1/stations/{sid}")
    call("station_lines", "GET", f"/api/v1/stations/{sid}/lines")
    call("walking_time", "POST", "/api/v1/walking-time-estimation", json_body={
        "origin_longitude": float(station.get("longitude", 103.83)) + 0.001,
        "origin_latitude": float(station.get("latitude", 1.43)) + 0.001,
        "target_station_id": sid})
    call("travel_experience", "POST", "/api/v1/travel-experience/evaluate", json_body={
        "eta_minutes": 5.8, "predicted_load_rate": 0.35,
        "predicted_load_level": "seats_available", "transfer_count": 0,
        "walk_time_minutes": 4.0, "avg_service_frequency": 10.0,
        "station_flow_level": "high", "congestion_score": 0.3,
        "reliability_score": 84})
    if len(stations) >= 2:
        second = stations[1]
        call("heatmap_post", "POST", "/api/v1/map/traffic-heatmap", json_body={
            "route_id": "diag-route",
            "route_segments": [{
                "segment_order": 1, "line_id": line_id,
                "boarding_station_id": sid,
                "alighting_station_id": second.get("station_id") or second.get("id")}]})

call("history_flow_prediction", "GET", "/api/v1/history/passenger-flow/prediction")
call("history_passenger_load", "GET", "/api/v1/history/passenger-load")
call("locations_detail", "GET", "/api/v1/locations/1")

(EVIDENCE / "intelligence-api.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
