import asyncio
from threading import Event

import httpx
import pytest

from app.services.lta_service.client import LtaDataMallClient, LtaDataMallConfig
from app.services.weather_service import WeatherService


@pytest.mark.asyncio
@pytest.mark.parametrize("endpoint", ["arrival", "traffic", "weather"])
async def test_slow_client_initialisation_does_not_block_other_requests(monkeypatch, endpoint):
    entered, release = Event(), Event()

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return httpx.Response(200, json={"Services": [], "value": []}, request=httpx.Request("GET", url))

    def slow_client(**kwargs):
        entered.set()
        # The test coroutine must be able to release this gate while client
        # construction is still pending. Calling it on the event loop deadlocks.
        if not release.wait(timeout=3):
            raise AssertionError("HTTP client construction blocked the event loop")
        return FakeClient()

    monkeypatch.setattr(httpx, "AsyncClient", slow_client)
    lta = LtaDataMallClient(LtaDataMallConfig(account_key="test-only"))
    operation = (
        lta.get_bus_arrivals("09037", "190") if endpoint == "arrival"
        else lta.get_traffic_speed_bands() if endpoint == "traffic"
        else WeatherService().get_overview()
    )
    task = asyncio.create_task(operation)
    try:
        assert await asyncio.to_thread(entered.wait, 1)
        assert not task.done()
        release.set()
        result = await asyncio.wait_for(task, timeout=2)
        if endpoint != "weather":
            assert result == []
        else:
            assert result.available is False
    finally:
        release.set()
        if not task.done():
            task.cancel()
