"""Capture real LTA speeds and road-align the Orchard demo without writing the DB.

Run with the database tunnel and local API available. Captures remain local in
data/raw; rerunning deliberately captures a new, explicitly timestamped replay.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from app.core.intelligence_settings import settings
from app.db.session import SessionLocal
from app.models.bus_line import BusStation
from app.schemas.traffic_heatmap import TrafficHeatmapRouteSegmentRequest
from app.services.traffic_heatmap_service.service import TrafficHeatmapQuery, _load_route_segments

DEFAULT_OUTPUT = ROOT / "data/raw/traffic-demo/orchard.json"


def prepare(output: Path, max_pages: int, reuse_geometry: bool = False, origin: int = 9037, destination: int = 8057, reuse_speeds: bool = False) -> None:
    if not settings.lta_account_key:
        raise RuntimeError("LTA_ACCOUNT_KEY is required; no synthetic speeds are generated")
    output.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=90) as client:
        response = client.post("http://127.0.0.1:8001/api/v1/recommend-routes", json={
            "start_station_id": origin, "end_station_id": destination,
            "allow_transfer": True, "max_transfer_count": 2,
        })
        response.raise_for_status()
        recommendations = response.json()["data"]["items"]
        if len(recommendations) < 3:
            raise RuntimeError("The demo requires at least three actual candidate routes")
        requested = {}
        with SessionLocal() as db:
            station_metadata = {}
            for key, identifier in (("origin", origin), ("destination", destination)):
                station = db.get(BusStation, identifier)
                station_metadata[key] = {"station_id": identifier, "station_code": station.station_code, "station_name": station.station_name}
            for route in recommendations:
                legs = tuple(TrafficHeatmapRouteSegmentRequest(
                    segment_order=s["segment_order"], line_id=s["line_id"],
                    boarding_station_id=s["boarding_station_id"], alighting_station_id=s["alighting_station_id"],
                ) for s in route["segments"])
                for segment in _load_route_segments(db, TrafficHeatmapQuery(route_segments=legs)):
                    requested[segment.route_segment_id] = segment
        previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() and (reuse_geometry or reuse_speeds) else {}
        geometries, road_names, geometry_cache = {}, {}, {}
        for identifier, segment in requested.items():
            if reuse_geometry and identifier in previous.get("route_geometries", {}) and identifier in previous.get("route_roads", {}):
                geometries[identifier] = previous["route_geometries"][identifier]
                road_names[identifier] = previous["route_roads"][identifier]
                continue
            start, end = segment.coordinates[0], segment.coordinates[-1]
            key = (start, end)
            if key not in geometry_cache:
                print(f"Aligning station pair for {identifier}", flush=True)
                coordinates = f"{start[0]},{start[1]};{end[0]},{end[1]}"
                response = client.get(f"https://router.project-osrm.org/route/v1/driving/{coordinates}", params={
                    "overview": "full", "geometries": "geojson", "steps": "true",
                })
                response.raise_for_status()
                body = response.json()
                if body.get("code") != "Ok":
                    raise RuntimeError(f"Road alignment failed for {identifier}")
                road = body["routes"][0]
                direct = sum(((b[0]-a[0])**2+(b[1]-a[1])**2)**0.5 * 111320 for a,b in zip(segment.coordinates,segment.coordinates[1:]))
                if road["distance"] > max(1200, direct * 3):
                    raise RuntimeError(f"Road alignment makes an unexpected detour for {identifier}")
                geometry_cache[key] = (road["geometry"]["coordinates"], sorted({s["name"] for leg in road["legs"] for s in leg["steps"] if s.get("name")}))
            geometries[identifier], road_names[identifier] = geometry_cache[key]
        print(f"Road-aligned {len(geometries)} bus segments ({len(geometry_cache)} unique station pairs)", flush=True)
        observed_at = previous["observed_at"] if reuse_speeds else datetime.now(ZoneInfo("Asia/Singapore")).isoformat()
        rows = previous["value"] if reuse_speeds else []
        complete = previous.get("collection_complete", False) if reuse_speeds else False
        for page in range(0 if reuse_speeds else max_pages):
            response = client.get(settings.lta_base_url.rstrip("/") + "/v4/TrafficSpeedBands",
                params={"$skip": page * 500}, headers={"AccountKey": settings.lta_account_key, "Accept": "application/json"})
            response.raise_for_status()
            batch = response.json().get("value", [])
            rows.extend(batch)
            print(f"Captured official traffic page {page + 1}: {len(rows)} links", flush=True)
            if len(batch) < 500:
                complete = True
                break
    document = {
        "source": "LTA/TrafficSpeedBands", "observed_at": observed_at,
        "capture_finished_at": previous["capture_finished_at"] if reuse_speeds else datetime.now(ZoneInfo("Asia/Singapore")).isoformat(),
        "collection_complete": complete, "page_limit": max_pages,
        "geometry_source": "OSRM/OpenStreetMap driving between consecutive official bus stops",
        **station_metadata,
        "route_geometries": geometries, "route_roads": road_names,
        "recommendations": recommendations,
        "value": list({str(row["LinkID"]): row for row in rows}.values()),
    }
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary.replace(output)
    print(f"Saved {len(rows)} real road observations to {output}; time={observed_at}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-pages", type=int, choices=range(1, 101), default=10)
    parser.add_argument("--reuse-geometry", action="store_true", help="Reuse the previously audited road geometry while recapturing speeds")
    parser.add_argument("--reuse-speeds", action="store_true", help="Keep the original timestamped LTA capture while road-aligning a different journey")
    parser.add_argument("--origin", type=int, default=9037)
    parser.add_argument("--destination", type=int, default=8057)
    args = parser.parse_args()
    prepare(args.output, args.max_pages, args.reuse_geometry, args.origin, args.destination, args.reuse_speeds)
