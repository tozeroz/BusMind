from datetime import timedelta
import json

import pytest

from app.core.time_utils import now_local
from app.services.traffic_heatmap_service import service as s
from backend.tests.test_traffic_heatmap_api import db_session, _add_line
from app.models.transit_extra import TrafficSpeedBand


def road(coords, link=1):
    return s._TrafficRecord(link, "Test Road", "A", tuple(coords), 2, 10, 19, 6/7, now_local().replace(tzinfo=None))


def route(coords):
    return s._RouteSegment("route", 1, 1, "Test Road", tuple(coords))


def test_opposite_direction_is_rejected_even_for_short_links():
    path=route(((103.8,1.3),(103.81,1.3)))
    for coordinates in [((103.809,1.3001),(103.801,1.3001)), ((103.80505,1.3),(103.805,1.3))]:
        assert s._best_route_match(road(coordinates), [path], 120) is None


def test_endpoint_touch_does_not_invent_a_coloured_span():
    path=route(((103.8,1.3),(103.81,1.3)))
    assert s._best_route_match(road(((103.81,1.3),(103.82,1.3))), [path], 120) is None


def test_long_link_is_not_matched_just_because_its_endpoint_is_nearby():
    path=route(((103.8,1.3),(103.81,1.3)))
    # Midpoint is ~550m north. The old two-point "midpoint" was the end.
    assert s._best_route_match(road(((103.801,1.31),(103.809,1.3))), [path], 120) is None


def test_overlaps_choose_nearest_road_and_preserve_gaps():
    traffic=road(((103.801,1.3),(103.809,1.3)))
    far=s._Match(0,traffic,20,.5,.1,.9,20)
    near=s._Match(0,road(traffic.coordinates,2),2,.5,.4,.6,2)
    matches,gaps=s._partition_matches([far,near])
    assert [(m.start_projection,m.end_projection,m.traffic.link_id) for m in matches]==[(.1,.4,1),(.4,.6,2),(.6,.9,1)]
    assert gaps==[(0,.1),(.9,1)]


def test_expired_database_readings_are_not_coloured(db_session):
    line,_,_,_=_add_line(db_session,"OLD",103.8,103.81,1.3)
    db_session.add(TrafficSpeedBand(query_time=now_local().replace(tzinfo=None)-timedelta(days=30), link_id=1,
        speed_band=2,start_lon=103.801,start_lat=1.3,end_lon=103.809,end_lat=1.3))
    db_session.commit()
    result=s.get_traffic_heatmap(db_session,s.TrafficHeatmapQuery(line_ids=(line.line_id,)))
    assert result.matched_count==0
    assert all(x.data_status=="no_data" for x in result.traffic_segments)


def test_replay_retains_timestamp_geometry_and_excludes_parallel_road(db_session,tmp_path,monkeypatch):
    line,_,_,segment=_add_line(db_session,"REPLAY",103.8,103.81,1.3)
    db_session.commit()
    observed=(now_local()-timedelta(days=30)).isoformat()
    def observation(link,name,lat):
        return {"LinkID":link,"RoadName":name,"SpeedBand":2,"MinimumSpeed":"10","MaximumSpeed":"19",
            "StartLon":"103.801","StartLat":str(lat),"EndLon":"103.809","EndLat":str(lat)}
    capture={"source":"LTA/TrafficSpeedBands","observed_at":observed,
        "route_geometries":{segment.segment_id:[[103.8,1.3],[103.81,1.3]]},
        "route_roads":{segment.segment_id:["Test Road"]},
        "value":[observation(1,"TEST ROAD",1.30005),observation(2,"PARALLEL ROAD",1.3)]}
    path=tmp_path/"capture.json";path.write_text(json.dumps(capture),encoding="utf-8")
    monkeypatch.setenv("BUSMIND_TRAFFIC_REPLAY_FILE",str(path))
    result=s.get_traffic_heatmap(db_session,s.TrafficHeatmapQuery(line_ids=(line.line_id,)))
    assert result.replay is True
    assert result.geometry_source=="OSRM/OpenStreetMap"
    assert result.matched_count==1 and result.no_data_count==2
    coloured=[x for x in result.traffic_segments if x.link_id]
    assert coloured[0].link_id==1 and coloured[0].data_status=="replay"
    assert result.observed_at.date()==s.datetime.fromisoformat(observed).date()


def test_crossing_link_is_loaded_when_endpoints_are_outside_bounds(db_session):
    db_session.add(TrafficSpeedBand(query_time=now_local().replace(tzinfo=None),link_id=7,speed_band=6,
        start_lon=103.79,start_lat=1.3,end_lon=103.82,end_lat=1.3))
    db_session.commit()
    rows=s._latest_traffic_rows(db_session,(1.299,1.301,103.8,103.81),None)
    assert [r.link_id for r in rows]==[7]


def test_station_lookup_accepts_exact_stop_code(db_session):
    from app.services.bus_service import get_station_list
    _,start,_,_=_add_line(db_session,"STOP",103.8,103.81,1.3)
    db_session.commit()
    result=get_station_list(db_session,station_name=start.station_code)
    assert [station.station_id for station in result.stations]==[start.station_id]
