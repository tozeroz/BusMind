from __future__ import annotations

from threading import RLock
from types import SimpleNamespace

import pytest

from app.services.intelligence_gateway_mysql import MySQLTransitGateway


@pytest.mark.asyncio
async def test_missing_congestion_does_not_fall_back_to_demo_stations():
    """Real stations must not be looked up in the demo gateway.

    A missing traffic match used to call DemoIntelligenceGateway, which raised
    "station 66011 not found" for real stations and turned a valid route into
    a 404.  The gateway now returns None so the experience service applies its
    normal default.
    """

    fallback_called = False

    async def _unexpected_fallback(*_args):
        nonlocal fallback_called
        fallback_called = True
        raise AssertionError("demo fallback should not be used for real stations")

    gateway = MySQLTransitGateway.__new__(MySQLTransitGateway)
    gateway.repository = SimpleNamespace(
        get_route_congestion_score=lambda *_args: None,
    )
    gateway.fallback = SimpleNamespace(
        get_route_congestion_score=_unexpected_fallback,
    )
    gateway._db_lock = RLock()

    result = await gateway.get_route_congestion_score(140, 66011, 66021)

    assert result is None
    assert fallback_called is False
