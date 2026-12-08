"""Backend adapters for the shared transit graph route search."""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from threading import RLock
from time import monotonic

from sqlalchemy import select
from sqlalchemy.orm import Session

from algorithm.routing.transit_graph import (
    CandidateRoute,
    GraphNode,
    InternalCandidate,
    RideEdge,
    TransitGraphSearch,
    TransitGraphSnapshot,
)
from app.core.config import settings as app_settings
from app.models.bus_line import BusLine, BusStation, LineStation
from app.models.bus_vehicle import BusVehicle
from app.services.intelligence_gateway import CandidateRouteData, RouteSegmentData

logger = logging.getLogger(__name__)


class TransitGraphBuilder:
    """Builds a shared ``TransitGraphSnapshot`` from the backend database."""

    def __init__(self, db: Session | object) -> None:
        self.db = db

    def _session(self) -> Session:
        if isinstance(self.db, Session):
            return self.db
        raw_db = getattr(self.db, "db", None)
        if isinstance(raw_db, Session):
            return raw_db
        raise TypeError("TransitGraphBuilder requires a SQLAlchemy Session or TransitRepository")

    def build(self) -> TransitGraphSnapshot:
        session = self._session()
        active_line_ids = (
            select(BusVehicle.line_id)
            .where(BusVehicle.status != "offline")
            .distinct()
        )
        line_station_rows = (
            session.execute(
                select(
                    LineStation.line_id,
                    LineStation.order_index,
                    LineStation.station_id,
                    LineStation.line_name,
                    BusLine.line_name.label("parent_line_name"),
                    BusLine.line_code,
                    BusLine.status,
                )
                .join(BusLine, BusLine.line_id == LineStation.line_id)
                .where(BusLine.status.in_(("running", "active")))
                .where(LineStation.line_id.in_(active_line_ids))
                .order_by(LineStation.line_id, LineStation.order_index)
            )
            .all()
        )

        per_line: dict[int, list[tuple[int, int]]] = defaultdict(list)
        line_names: dict[int, str] = {}
        for line_id, order_index, station_id, line_name, parent_line_name, service_no, _status in line_station_rows:
            per_line[int(line_id)].append((int(order_index), int(station_id)))
            name = line_name or parent_line_name or service_no or f"line-{line_id}"
            line_names[int(line_id)] = str(name)

        ride_edges: dict[GraphNode, list[RideEdge]] = defaultdict(list)
        station_to_nodes: dict[int, list[GraphNode]] = defaultdict(list)
        node_station: dict[GraphNode, int] = {}

        for line_id, entries in per_line.items():
            entries.sort(key=lambda item: item[0])
            for (order_index, station_id), (next_order, next_station_id) in zip(entries, entries[1:]):
                from_node = GraphNode(line_id=line_id, stop_sequence=order_index)
                to_node = GraphNode(line_id=line_id, stop_sequence=next_order)
                ride_edges[from_node].append(RideEdge(to_node=to_node, to_station_id=next_station_id))
                node_station[from_node] = station_id
                node_station[to_node] = next_station_id
                station_to_nodes[station_id].append(from_node)
                station_to_nodes[next_station_id].append(to_node)

        active_station_ids = set(node_station.values())
        station_lookup = {
            int(station.station_id): station
            for station in session.execute(
                select(BusStation).where(BusStation.station_id.in_(active_station_ids))
            ).scalars()
        } if active_station_ids else {}

        return TransitGraphSnapshot(
            ride_edges={node: tuple(edges) for node, edges in ride_edges.items()},
            transfer_links={station_id: tuple(nodes) for station_id, nodes in station_to_nodes.items()},
            line_names=line_names,
            node_station=node_station,
            station_lookup=station_lookup,
        )


def _to_backend_candidate(candidate: CandidateRoute) -> CandidateRouteData:
    return CandidateRouteData(
        route_id=candidate.route_id,
        vehicle_id=candidate.vehicle_id,
        line_ids=candidate.line_ids,
        segments=tuple(
            RouteSegmentData(
                segment_order=segment.segment_order,
                line_id=segment.line_id,
                line_name=segment.line_name,
                boarding_station_id=segment.boarding_station_id,
                alighting_station_id=segment.alighting_station_id,
                ride_time_minutes=segment.ride_time_minutes,
            )
            for segment in candidate.segments
        ),
        boarding_station_id=candidate.boarding_station_id,
        alighting_station_id=candidate.alighting_station_id,
        walk_time_minutes=candidate.walk_time_minutes,
        ride_time_minutes=candidate.ride_time_minutes,
        transfer_count=candidate.transfer_count,
    )


class TransitGraphSnapshotCache:
    def __init__(self, ttl_seconds: int | None = None) -> None:
        self._snapshot: TransitGraphSnapshot | None = None
        self._loaded_at = 0.0
        self._ttl_seconds = (
            ttl_seconds
            if ttl_seconds is not None
            else app_settings.TRANSIT_GRAPH_CACHE_TTL_SECONDS
        )
        self._lock = RLock()

    @property
    def ttl_seconds(self) -> int:
        return self._ttl_seconds

    def get(self, db: Session | object) -> TransitGraphSnapshot:
        now = monotonic()
        if self._snapshot is not None and now - self._loaded_at < self._ttl_seconds:
            logger.debug(
                "transit_graph cache hit age_seconds=%.1f ttl_seconds=%d",
                now - self._loaded_at,
                self._ttl_seconds,
            )
            return self._snapshot

        with self._lock:
            now = monotonic()
            if self._snapshot is None or now - self._loaded_at >= self._ttl_seconds:
                started = monotonic()
                logger.info(
                    "transit_graph snapshot build started (cold=%s ttl_seconds=%d)",
                    self._snapshot is None,
                    self._ttl_seconds,
                )
                self._snapshot = TransitGraphBuilder(db).build()
                self._loaded_at = now
                logger.info(
                    "transit_graph snapshot build finished in %.1f ms "
                    "(nodes=%d ride_edges=%d stations=%d lines=%d)",
                    (monotonic() - started) * 1000,
                    len(self._snapshot.node_station),
                    sum(len(edges) for edges in self._snapshot.ride_edges.values()),
                    len(self._snapshot.station_lookup),
                    len(self._snapshot.line_names),
                )
            return self._snapshot

    def refresh(self, db: Session | object) -> TransitGraphSnapshot:
        """Rebuild the snapshot immediately (used by startup prewarm/scripts)."""

        with self._lock:
            self._snapshot = None
            self._loaded_at = 0.0
        return self.get(db)

    def invalidate(self) -> None:
        with self._lock:
            self._snapshot = None
            self._loaded_at = 0.0


transit_graph_cache = TransitGraphSnapshotCache()


def warm_transit_graph_cache() -> TransitGraphSnapshot:
    """Build the snapshot from a dedicated session.

    Safe to run from a background thread during application startup; database
    errors are raised to the caller so they can be logged without blocking the
    server from coming up.
    """

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        return transit_graph_cache.refresh(db)


@dataclass
class TransitGraphService:
    """Backend wrapper that owns the snapshot lifecycle."""

    db: Session | object
    _snapshot: TransitGraphSnapshot | None = field(default=None, init=False)

    def refresh(self) -> TransitGraphSnapshot:
        transit_graph_cache.invalidate()
        self._snapshot = transit_graph_cache.get(self.db)
        return self._snapshot

    @property
    def snapshot(self) -> TransitGraphSnapshot:
        return transit_graph_cache.get(self.db)

    def find_candidates(
        self,
        start_station_id: int,
        end_station_id: int,
        max_transfer: int = 2,
        max_candidates: int = 6,
    ) -> list[CandidateRouteData]:
        routes = TransitGraphSearch(self.snapshot).find_candidates(
            start_station_id=start_station_id,
            end_station_id=end_station_id,
            max_transfer=max_transfer,
            max_candidates=max_candidates,
        )
        return [_to_backend_candidate(route) for route in routes]


__all__ = [
    "GraphNode",
    "RideEdge",
    "TransitGraphSnapshot",
    "TransitGraphBuilder",
    "TransitGraphSearch",
    "TransitGraphService",
    "TransitGraphSnapshotCache",
    "transit_graph_cache",
    "warm_transit_graph_cache",
    "InternalCandidate",
]
