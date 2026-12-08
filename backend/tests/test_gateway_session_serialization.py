from __future__ import annotations
import asyncio
from threading import Event, Lock
import time
from types import SimpleNamespace
import pytest
from app.cache.memory_cache_provider import MemoryCacheProvider
from app.cache.cache_keys import bus_arrival_service
from app.core.time_utils import now_local
from app.services.intelligence_gateway_mysql import MySQLTransitGateway


def test_shared_session_calls_are_serial_and_keyword_arguments_are_forwarded():
    gateway=MySQLTransitGateway(object())
    active=0
    peak=0
    guard=Lock()
    def query(*,value):
        nonlocal active,peak
        with guard:
            active+=1
            peak=max(peak,active)
        try:
            time.sleep(0.005)
            return value
        finally:
            with guard:active-=1
    async def exercise():
        results=await asyncio.gather(*(gateway._run_with_lock(query,value=i) for i in range(12)))
        assert results==list(range(12))
    asyncio.run(exercise())
    assert peak==1


def test_cancelled_await_does_not_allow_another_query_to_enter_running_session():
    gateway=MySQLTransitGateway(object())
    first_entered=Event()
    release=Event()
    second_entered=Event()
    def first_query():
        first_entered.set()
        assert release.wait(2)
    def second_query():second_entered.set()
    async def exercise():
        first=asyncio.create_task(gateway._run_with_lock(first_query))
        assert await asyncio.to_thread(first_entered.wait,1)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):await first
        second=asyncio.create_task(gateway._run_with_lock(second_query))
        try:
            await asyncio.sleep(0.03)
            assert not second_entered.is_set()
        finally:release.set()
        await second
        assert second_entered.is_set()
    asyncio.run(exercise())


def test_concurrent_cache_line_lookups_share_repository_session_lock():
    active=0
    peak=0
    guard=Lock()
    def lookup(result):
        nonlocal active,peak
        with guard:
            active+=1
            peak=max(peak,active)
        try:
            time.sleep(0.003)
            return result
        finally:
            with guard:active-=1
    cache=MemoryCacheProvider()
    cache.set(bus_arrival_service('12345','15'),{'eta_minutes':4,'estimated_arrival':now_local(),'load_code':'SEA'})
    gateway=MySQLTransitGateway(object(),cache=cache)
    gateway.repository=SimpleNamespace(
        get_station=lambda station_id:lookup(SimpleNamespace(bus_stop_code='12345')),
        get_vehicle=lambda vehicle_id:lookup(SimpleNamespace(line_id=1)),
        get_line=lambda line_id:lookup(SimpleNamespace(service_no='15')),
    )
    async def exercise():
        results=await asyncio.gather(*(gateway.get_latest_eta_status(101,1,line_id=1) for _ in range(8)))
        assert all(r.eta_minutes==4 for r in results)
    asyncio.run(exercise())
    assert peak==1
