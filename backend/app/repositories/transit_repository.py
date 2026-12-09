from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import asin, cos, radians, sin, sqrt

from sqlalchemy import desc, func, or_, select, text
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.models.bus_line import (
    BusLine,
    BusStation,
    LineStation,
)
from app.models.bus_vehicle import BusVehicle
from app.models.history import EtaPrediction as BusEtaStatus
from app.models.history import LoadPrediction as BusLoadStatus
from app.models.history import PassengerFlowTrend
from app.models.transit_extra import LtaBusArrival, MapRoadSegment, TrafficSpeedBand


@dataclass(frozen=True, slots=True)
class RouteSegmentRecord:
    segment_order: int
    line_id: int
    line_name: str
    boarding_station_id: int
    alighting_station_id: int
    ride_time_minutes: float


@dataclass(frozen=True, slots=True)
class CandidateRouteRecord:
    route_id: str
    vehicle_id: int
    line_ids: tuple[int, ...]
    segments: tuple[RouteSegmentRecord, ...]
    boarding_station_id: int
    alighting_station_id: int
    walk_time_minutes: float
    ride_time_minutes: float
    transfer_count: int


@dataclass(frozen=True, slots=True)
class SegmentTrafficRecord:
    link_id: int | None
    road_name: str | None
    speed_band: int
    congestion_score: float | None
    minimum_speed_kmh: float | None
    maximum_speed_kmh: float | None
    query_time: datetime


class TransitRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_station(self, station_id: int) -> BusStation | None:
        return self.db.query(BusStation).filter(BusStation.station_id == station_id).first()

    def get_arrival_services(self, station_id: int) -> list[dict]:
        rows = (self.db.query(BusLine).join(LineStation, LineStation.line_id == BusLine.line_id)
                .filter(LineStation.station_id == station_id).all())
        return [{"line_id": int(row.line_id), "service_no": str(row.service_no),
                 "direction": row.direction, "destination_stop_code": row.end_station}
                for row in rows]

    def search_stations(self, keyword: str, limit: int = 8) -> list[BusStation]:
        """Find stations by partial station name or stop code.

        Used by the AI assistant to turn free-text station names into ids.
        Ranking (exact -> prefix -> contains) is done by the caller because it
        needs locale-aware normalization.
        """

        keyword = (keyword or "").strip()
        if not keyword:
            return []
        pattern = f"%{keyword}%"
        return (
            self.db.query(BusStation)
            .filter(
                or_(
                    BusStation.station_name.ilike(pattern),
                    BusStation.station_code.ilike(pattern),
                )
            )
            .order_by(BusStation.station_name.asc())
            .limit(limit)
            .all()
        )

    def get_vehicle(self, vehicle_id: int) -> BusVehicle | None:
        return self.db.query(BusVehicle).filter(BusVehicle.vehicle_id == vehicle_id).first()

    def get_latest_vehicle_for_line(self, line_id: int) -> BusVehicle | None:
        """Return the vehicle used to enrich a graph-search candidate."""
        return self._latest_vehicle_for_line(line_id)

    def get_latest_vehicles_for_lines(
        self, line_ids: tuple[int, ...]
    ) -> dict[int, BusVehicle]:
        """Return ``{line_id: latest_vehicle}`` for each requested line.

        Batches the per-line query into a single round-trip so the gateway
        can enrich every graph candidate without blocking the event loop
        once per line.
        """

        if not line_ids:
            return {}
        unique_ids = tuple(sorted({int(line_id) for line_id in line_ids}))
        latest_per_line = (
            self.db.query(BusVehicle)
            .filter(BusVehicle.line_id.in_(unique_ids))
            .filter(BusVehicle.status != "offline")
            .order_by(
                BusVehicle.line_id.asc(),
                desc(BusVehicle.last_updated_at),
                desc(BusVehicle.updated_at),
            )
            .all()
        )
        best: dict[int, BusVehicle] = {}
        for vehicle in latest_per_line:
            line_id = int(vehicle.line_id)
            if line_id not in best:
                best[line_id] = vehicle
        return best

    def get_line(self, line_id: int) -> BusLine | None:
        return self.db.query(BusLine).filter(BusLine.line_id == line_id).first()

    def get_latest_eta(
        self,
        vehicle_id: int | None = None,
        target_station_id: int | None = None,
        line_id: int | None = None,
    ) -> BusEtaStatus | None:
        query = self.db.query(BusEtaStatus)
        if vehicle_id is not None:
            query = query.filter(BusEtaStatus.vehicle_id == vehicle_id)
        if target_station_id is not None:
            query = query.filter(BusEtaStatus.target_station_id == target_station_id)
        if line_id is not None:
            query = query.filter(BusEtaStatus.line_id == line_id)
        return query.order_by(desc(BusEtaStatus.query_time)).first()

    def get_latest_load(
        self,
        vehicle_id: int | None = None,
        station_id: int | None = None,
        line_id: int | None = None,
    ) -> BusLoadStatus | None:
        query = self.db.query(BusLoadStatus)
        if vehicle_id is not None:
            query = query.filter(BusLoadStatus.vehicle_id == vehicle_id)
        if station_id is not None:
            query = query.filter(BusLoadStatus.station_id == station_id)
        if line_id is not None:
            query = query.filter(BusLoadStatus.line_id == line_id)
        return query.order_by(desc(BusLoadStatus.query_time)).first()

    def get_recent_lta_arrival(
        self,
        station_id: int | None = None,
        bus_stop_code: str | None = None,
        service_no: str | None = None,
        vehicle_id: int | None = None,
        line_id: int | None = None,
    ) -> LtaBusArrival | None:
        query = self.db.query(LtaBusArrival)
        if station_id is not None:
            query = query.filter(LtaBusArrival.station_id == station_id)
        if bus_stop_code is not None:
            query = query.filter(LtaBusArrival.bus_stop_code == bus_stop_code)
        if service_no is not None:
            query = query.filter(LtaBusArrival.service_no == service_no)
        if vehicle_id is not None:
            query = query.filter(LtaBusArrival.vehicle_id == vehicle_id)
        if line_id is not None:
            query = query.filter(LtaBusArrival.line_id == line_id)
        return query.order_by(desc(LtaBusArrival.query_time)).first()

    def find_nearest_station(self, longitude: float, latitude: float) -> BusStation | None:
        lat_delta = 3.0 / 111.32
        lon_delta = 3.0 / (111.32 * max(cos(radians(latitude)), 0.01))
        stations = (
            self.db.query(BusStation)
            .filter(BusStation.status == "active")
            .filter(BusStation.longitude.isnot(None), BusStation.latitude.isnot(None))
            .filter(BusStation.latitude >= latitude - lat_delta)
            .filter(BusStation.latitude <= latitude + lat_delta)
            .filter(BusStation.longitude >= longitude - lon_delta)
            .filter(BusStation.longitude <= longitude + lon_delta)
            .all()
        )
        if not stations:
            return None
        return min(
            stations,
            key=lambda station: _haversine_meters(
                longitude,
                latitude,
                float(station.longitude),
                float(station.latitude),
            ),
        )

    def get_station_flow_level(self, station_id: int, hour: int) -> str:
        profile = self._station_flow_hourly_profile(station_id, hour)
        if profile and profile.get("dominant_flow_level"):
            return str(profile["dominant_flow_level"])
        rows = (
            self.db.query(PassengerFlowTrend.flow_level, func.count(PassengerFlowTrend.flow_record_id))
            .filter(PassengerFlowTrend.target_type == "station")
            .filter(PassengerFlowTrend.target_id == station_id)
            .filter(PassengerFlowTrend.record_hour == hour)
            .filter(PassengerFlowTrend.flow_level.isnot(None))
            .group_by(PassengerFlowTrend.flow_level)
            .order_by(desc(func.count(PassengerFlowTrend.flow_record_id)))
            .all()
        )
        if rows:
            return str(rows[0][0])
        fallback = (
            self.db.query(PassengerFlowTrend.flow_level)
            .filter(PassengerFlowTrend.target_type == "station")
            .filter(PassengerFlowTrend.target_id == station_id)
            .filter(PassengerFlowTrend.flow_level.isnot(None))
            .order_by(desc(PassengerFlowTrend.record_time))
            .first()
        )
        return str(fallback[0]) if fallback else "medium"

    def get_station_flow_average(self, station_id: int, hour: int) -> float | None:
        profile = self._station_flow_hourly_profile(station_id, hour)
        if profile and profile.get("avg_total_flow") is not None:
            return float(profile["avg_total_flow"])
        value = (
            self.db.query(func.avg(PassengerFlowTrend.total_flow))
            .filter(PassengerFlowTrend.target_type == "station")
            .filter(PassengerFlowTrend.target_id == station_id)
            .filter(PassengerFlowTrend.record_hour == hour)
            .scalar()
        )
        if value is not None:
            return float(value)
        fallback = (
            self.db.query(func.avg(PassengerFlowTrend.total_flow))
            .filter(PassengerFlowTrend.target_type == "station")
            .filter(PassengerFlowTrend.target_id == station_id)
            .scalar()
        )
        return float(fallback) if fallback is not None else None

    def get_line_frequency_minutes(self, line_id: int) -> float | None:
        line = self.get_line(line_id)
        if line is None or line.avg_service_frequency is None:
            return None
        return float(line.avg_service_frequency)

    def get_segment_traffic(
        self,
        *,
        link_id: int | None = None,
        segment_id: str | None = None,
        road_name: str | None = None,
        start_lon: float | None = None,
        start_lat: float | None = None,
        end_lon: float | None = None,
        end_lat: float | None = None,
    ) -> SegmentTrafficRecord | None:
        if link_id is not None:
            row = (
                self.db.query(TrafficSpeedBand)
                .filter(TrafficSpeedBand.link_id == link_id)
                .order_by(desc(TrafficSpeedBand.query_time))
                .first()
            )
            return _traffic_record(row) if row is not None else None

        if segment_id is not None:
            segment = (
                self.db.query(MapRoadSegment)
                .filter(MapRoadSegment.segment_id == segment_id)
                .first()
            )
            if segment is None:
                return None
            start_lon = float(segment.start_lon)
            start_lat = float(segment.start_lat)
            end_lon = float(segment.end_lon)
            end_lat = float(segment.end_lat)

        if road_name:
            row = (
                self.db.query(TrafficSpeedBand)
                .filter(TrafficSpeedBand.road_name == road_name)
                .order_by(desc(TrafficSpeedBand.query_time))
                .first()
            )
            if row is not None:
                return _traffic_record(row)

        if None in {start_lon, start_lat, end_lon, end_lat}:
            return None

        target_mid_lon = (float(start_lon) + float(end_lon)) / 2
        target_mid_lat = (float(start_lat) + float(end_lat)) / 2
        traffic_mid_lon = (TrafficSpeedBand.start_lon + TrafficSpeedBand.end_lon) / 2
        traffic_mid_lat = (TrafficSpeedBand.start_lat + TrafficSpeedBand.end_lat) / 2
        distance_squared = (
            (traffic_mid_lon - target_mid_lon) * (traffic_mid_lon - target_mid_lon)
            + (traffic_mid_lat - target_mid_lat) * (traffic_mid_lat - target_mid_lat)
        )
        latest_time = select(func.max(TrafficSpeedBand.query_time)).scalar_subquery()
        latest_snapshot = self.db.query(TrafficSpeedBand).filter(
            TrafficSpeedBand.query_time == latest_time
        )

        # Keep the candidate set local to the route segment. Coordinate columns are
        # not spatially indexed yet, but filtering and sorting in MySQL avoids
        # transferring and materializing the entire latest snapshot in Python.
        search_radius_degrees = 0.03
        nearest = (
            latest_snapshot
            .filter(
                traffic_mid_lon.between(
                    target_mid_lon - search_radius_degrees,
                    target_mid_lon + search_radius_degrees,
                )
            )
            .filter(
                traffic_mid_lat.between(
                    target_mid_lat - search_radius_degrees,
                    target_mid_lat + search_radius_degrees,
                )
            )
            .order_by(distance_squared)
            .first()
        )
        if nearest is None:
            nearest = latest_snapshot.order_by(distance_squared).first()
        if nearest is None:
            return None
        return _traffic_record(nearest)

    def get_candidate_routes(
        self,
        start_station_id: int,
        end_station_id: int,
        max_transfer_count: int,
        limit: int = 5,
    ) -> list[CandidateRouteRecord]:
        if start_station_id == end_station_id:
            return []
        routes = self._direct_routes(start_station_id, end_station_id, limit)
        if len(routes) >= limit or max_transfer_count <= 0:
            return routes[:limit]
        routes.extend(
            self._one_transfer_routes(
                start_station_id,
                end_station_id,
                limit=max(0, limit - len(routes)),
                existing_route_ids={route.route_id for route in routes},
            )
        )
        return routes[:limit]

    def get_route_congestion_score(
        self,
        line_id: int,
        start_station_id: int,
        end_station_id: int,
    ) -> float | None:
        start = self._line_station_for_station(line_id, start_station_id)
        end = self._line_station_for_station(line_id, end_station_id)
        if start is None or end is None:
            return None
        start_order = int(start.order_index)
        end_order = int(end.order_index)
        if end_order <= start_order:
            return None

        segments = (
            self.db.query(MapRoadSegment)
            .filter(MapRoadSegment.line_id == line_id)
            .filter(MapRoadSegment.stop_sequence >= start_order)
            .filter(MapRoadSegment.stop_sequence < end_order)
            .order_by(MapRoadSegment.stop_sequence)
            .all()
        )
        if not segments:
            return None

        weighted_total = 0.0
        total_weight = 0.0
        for segment in segments:
            traffic = self.get_segment_traffic(
                start_lon=float(segment.start_lon),
                start_lat=float(segment.start_lat),
                end_lon=float(segment.end_lon),
                end_lat=float(segment.end_lat),
            )
            if traffic is None or traffic.congestion_score is None:
                continue
            weight = float(segment.ride_time_minutes or segment.segment_distance_km or 1.0)
            weighted_total += float(traffic.congestion_score) * weight
            total_weight += weight
        if total_weight <= 0:
            return None
        return round(weighted_total / total_weight, 4)

    def get_remaining_stop_count(self, vehicle_id: int, target_station_id: int) -> int:
        vehicle = self.get_vehicle(vehicle_id)
        if vehicle is None:
            return 1
        target = self._line_station_for_station(vehicle.line_id, target_station_id)
        if target is None:
            return 1
        current = None
        if vehicle.current_station_id is not None:
            current = self._line_station_for_station(vehicle.line_id, int(vehicle.current_station_id))
        if current is None and vehicle.next_station_id is not None:
            current = self._line_station_for_station(vehicle.line_id, int(vehicle.next_station_id))
        if current is None:
            return 1
        return max(1, int(target.order_index) - int(current.order_index))

    def _direct_routes(self, start_station_id: int, end_station_id: int, limit: int) -> list[CandidateRouteRecord]:
        rows = (
            self.db.query(LineStation, BusLine)
            .join(BusLine, BusLine.line_id == LineStation.line_id)
            .filter(LineStation.station_id == start_station_id)
            .filter(BusLine.status == "running")
            .order_by(LineStation.line_id, LineStation.order_index)
            .all()
        )
        routes: list[CandidateRouteRecord] = []
        for start, line in rows:
            end = (
                self.db.query(LineStation)
                .filter(LineStation.line_id == start.line_id)
                .filter(LineStation.station_id == end_station_id)
                .filter(LineStation.order_index > start.order_index)
                .order_by(LineStation.order_index)
                .first()
            )
            if end is None:
                continue
            vehicle = self._latest_vehicle_for_line(int(start.line_id))
            if vehicle is None:
                continue
            ride_time = self._ride_time_minutes(start, end, line)
            routes.append(
                CandidateRouteRecord(
                    route_id=f"direct_{start.line_id}_{start_station_id}_{end_station_id}",
                    vehicle_id=int(vehicle.vehicle_id),
                    line_ids=(int(start.line_id),),
                    segments=(
                        RouteSegmentRecord(
                            1,
                            int(start.line_id),
                            str(line.line_name or start.line_name or line.service_no),
                            start_station_id,
                            end_station_id,
                            ride_time,
                        ),
                    ),
                    boarding_station_id=start_station_id,
                    alighting_station_id=end_station_id,
                    walk_time_minutes=4.0,
                    ride_time_minutes=ride_time,
                    transfer_count=0,
                )
            )
            if len(routes) >= limit:
                break
        return routes

    def _one_transfer_routes(
        self,
        start_station_id: int,
        end_station_id: int,
        limit: int,
        existing_route_ids: set[str],
    ) -> list[CandidateRouteRecord]:
        start_rows = (
            self.db.query(LineStation, BusLine)
            .join(BusLine, BusLine.line_id == LineStation.line_id)
            .filter(LineStation.station_id == start_station_id)
            .filter(BusLine.status == "running")
            .order_by(LineStation.line_id, LineStation.order_index)
            .all()
        )
        end_rows = (
            self.db.query(LineStation, BusLine)
            .join(BusLine, BusLine.line_id == LineStation.line_id)
            .filter(LineStation.station_id == end_station_id)
            .filter(BusLine.status == "running")
            .order_by(LineStation.line_id, LineStation.order_index)
            .all()
        )
        routes: list[CandidateRouteRecord] = []
        for start, first_line in start_rows:
            first_vehicle = self._latest_vehicle_for_line(int(start.line_id))
            if first_vehicle is None:
                continue
            for end, second_line in end_rows:
                if start.line_id == end.line_id:
                    continue
                if self._latest_vehicle_for_line(int(end.line_id)) is None:
                    continue
                transfer_station_id = self._find_transfer_station(start, end)
                if transfer_station_id is None:
                    continue
                first_end = self._line_station_after(int(start.line_id), transfer_station_id, int(start.order_index))
                second_start = self._line_station_before(int(end.line_id), transfer_station_id, int(end.order_index))
                if first_end is None or second_start is None:
                    continue
                first_ride = self._ride_time_minutes(start, first_end, first_line)
                second_ride = self._ride_time_minutes(second_start, end, second_line)
                route_id = f"transfer_{start.line_id}_{end.line_id}_{start_station_id}_{transfer_station_id}_{end_station_id}"
                if route_id in existing_route_ids:
                    continue
                routes.append(
                    CandidateRouteRecord(
                        route_id=route_id,
                        vehicle_id=int(first_vehicle.vehicle_id),
                        line_ids=(int(start.line_id), int(end.line_id)),
                        segments=(
                            RouteSegmentRecord(1, int(start.line_id), str(first_line.line_name or start.line_name or first_line.service_no), start_station_id, transfer_station_id, first_ride),
                            RouteSegmentRecord(2, int(end.line_id), str(second_line.line_name or end.line_name or second_line.service_no), transfer_station_id, end_station_id, second_ride),
                        ),
                        boarding_station_id=start_station_id,
                        alighting_station_id=end_station_id,
                        walk_time_minutes=6.0,
                        ride_time_minutes=round(first_ride + second_ride, 1),
                        transfer_count=1,
                    )
                )
                if len(routes) >= limit:
                    return routes
        return routes

    def _find_transfer_station(self, start: LineStation, end: LineStation) -> int | None:
        row = (
            self.db.query(LineStation.station_id)
            .filter(LineStation.line_id == start.line_id)
            .filter(LineStation.order_index > start.order_index)
            .filter(
                LineStation.station_id.in_(
                    self.db.query(LineStation.station_id)
                    .filter(LineStation.line_id == end.line_id)
                    .filter(LineStation.order_index < end.order_index)
                )
            )
            .order_by(LineStation.order_index)
            .first()
        )
        return int(row[0]) if row else None

    def _latest_vehicle_for_line(self, line_id: int) -> BusVehicle | None:
        return (
            self.db.query(BusVehicle)
            .filter(BusVehicle.line_id == line_id)
            .filter(BusVehicle.status != "offline")
            .order_by(desc(BusVehicle.last_updated_at), desc(BusVehicle.updated_at))
            .first()
        )

    def _line_station_for_station(self, line_id: int, station_id: int) -> LineStation | None:
        return (
            self.db.query(LineStation)
            .filter(LineStation.line_id == line_id)
            .filter(LineStation.station_id == station_id)
            .order_by(LineStation.order_index)
            .first()
        )

    def _line_station_after(self, line_id: int, station_id: int, after_sequence: int) -> LineStation | None:
        return (
            self.db.query(LineStation)
            .filter(LineStation.line_id == line_id)
            .filter(LineStation.station_id == station_id)
            .filter(LineStation.order_index > after_sequence)
            .order_by(LineStation.order_index)
            .first()
        )

    def _line_station_before(self, line_id: int, station_id: int, before_sequence: int) -> LineStation | None:
        return (
            self.db.query(LineStation)
            .filter(LineStation.line_id == line_id)
            .filter(LineStation.station_id == station_id)
            .filter(LineStation.order_index < before_sequence)
            .order_by(desc(LineStation.order_index))
            .first()
        )

    @staticmethod
    def _ride_time_minutes(start: LineStation, end: LineStation, line: BusLine) -> float:
        if start.route_distance_km is not None and end.route_distance_km is not None:
            distance = max(0.0, float(end.route_distance_km) - float(start.route_distance_km))
            if distance > 0:
                return round(max(3.0, distance / 22.0 * 60.0), 1)
        stop_count = max(1, int(end.order_index) - int(start.order_index))
        base_per_stop = 2.0
        if line.avg_service_frequency is not None:
            base_per_stop = 1.6 if float(line.avg_service_frequency) <= 8 else 2.1
        return round(max(3.0, stop_count * base_per_stop), 1)

    def _station_flow_hourly_profile(self, station_id: int, hour: int) -> dict | None:
        try:
            row = self.db.execute(
                text(
                    """
                    SELECT station_id, record_hour, avg_total_flow, dominant_flow_level
                    FROM v_station_flow_hourly_profile
                    WHERE station_id = :station_id AND record_hour = :record_hour
                    """
                ),
                {"station_id": station_id, "record_hour": hour},
            ).mappings().first()
            return dict(row) if row else None
        except (OperationalError, ProgrammingError):
            return None


def _haversine_meters(longitude_1: float, latitude_1: float, longitude_2: float, latitude_2: float) -> float:
    earth_radius = 6_371_000.0
    lon_1, lat_1, lon_2, lat_2 = map(radians, (longitude_1, latitude_1, longitude_2, latitude_2))
    delta_lon = lon_2 - lon_1
    delta_lat = lat_2 - lat_1
    value = sin(delta_lat / 2) ** 2 + cos(lat_1) * cos(lat_2) * sin(delta_lon / 2) ** 2
    return 2 * earth_radius * asin(sqrt(value))


def _traffic_record(row: TrafficSpeedBand) -> SegmentTrafficRecord:
    return SegmentTrafficRecord(
        link_id=int(row.link_id) if row.link_id is not None else None,
        road_name=str(row.road_name) if row.road_name else None,
        speed_band=int(row.speed_band),
        congestion_score=float(row.congestion_score) if row.congestion_score is not None else None,
        minimum_speed_kmh=float(row.minimum_speed_kmh) if row.minimum_speed_kmh is not None else None,
        maximum_speed_kmh=float(row.maximum_speed_kmh) if row.maximum_speed_kmh is not None else None,
        query_time=row.query_time,
    )

