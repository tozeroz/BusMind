from __future__ import annotations

from types import SimpleNamespace

from app.services.recommend_service import transit_graph


def _fake_snapshot() -> SimpleNamespace:
    return SimpleNamespace(
        node_station={},
        ride_edges={},
        station_lookup={},
        line_names={},
    )


def test_snapshot_cache_reuses_value_within_ttl(monkeypatch) -> None:
    builds: list[int] = []

    def fake_build(_self):
        builds.append(1)
        return _fake_snapshot()

    monkeypatch.setattr(transit_graph.TransitGraphBuilder, "build", fake_build)

    cache = transit_graph.TransitGraphSnapshotCache(ttl_seconds=60)
    first = cache.get(object())
    second = cache.get(object())

    assert first is second
    assert len(builds) == 1
    assert cache.ttl_seconds == 60


def test_snapshot_cache_rebuilds_after_ttl(monkeypatch) -> None:
    builds: list[int] = []

    def fake_build(_self):
        builds.append(1)
        return _fake_snapshot()

    monkeypatch.setattr(transit_graph.TransitGraphBuilder, "build", fake_build)

    cache = transit_graph.TransitGraphSnapshotCache(ttl_seconds=60)
    first = cache.get(object())
    cache._loaded_at -= 61  # simulate an expired snapshot
    second = cache.get(object())

    assert first is not second
    assert len(builds) == 2


def test_refresh_forces_a_rebuild(monkeypatch) -> None:
    builds: list[int] = []

    def fake_build(_self):
        builds.append(1)
        return _fake_snapshot()

    monkeypatch.setattr(transit_graph.TransitGraphBuilder, "build", fake_build)

    cache = transit_graph.TransitGraphSnapshotCache(ttl_seconds=60)
    cache.get(object())
    cache.refresh(object())

    assert len(builds) == 2
