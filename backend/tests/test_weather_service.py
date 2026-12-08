from __future__ import annotations

import httpx
import pytest

from app.api.v1.dependencies import get_weather_service
from app.schemas.weather import WeatherLocation, WeatherOverview
from app.services.weather_service import WeatherService

FORECAST_2H = {
    "area_metadata": [
        {
            "name": "Yishun",
            "label_location": {"latitude": 1.418, "longitude": 103.839},
        },
        {
            "name": "Ang Mo Kio",
            "label_location": {"latitude": 1.375, "longitude": 103.839},
        },
    ],
    "items": [
        {
            "update_timestamp": "2026-12-08T22:06:53+08:00",
            "timestamp": "2026-12-08T22:00:00+08:00",
            "valid_period": {
                "start": "2026-12-08T22:00:00+08:00",
                "end": "2026-12-09T00:00:00+08:00",
            },
            "forecasts": [
                {"area": "Yishun", "forecast": "Cloudy"},
                {"area": "Ang Mo Kio", "forecast": "Light Rain"},
            ],
        }
    ],
}

AIR_TEMPERATURE = {
    "metadata": {
        "stations": [
            {
                "id": "S80",
                "name": "Sembawang Meteorological Station",
                "location": {"latitude": 1.4247, "longitude": 103.8201},
            },
            {
                "id": "S109",
                "name": "Ang Mo Kio Avenue 5",
                "location": {"latitude": 1.3793, "longitude": 103.85},
            },
        ]
    },
    "items": [
        {
            "timestamp": "2026-12-08T22:14:00+08:00",
            "readings": [
                {"station_id": "S80", "value": 28.5},
                {"station_id": "S109", "value": 28.9},
            ],
        }
    ],
}

RAINFALL = {
    "metadata": {
        "stations": [
            {
                "id": "S231",
                "name": "S231",
                "location": {"latitude": 1.45384, "longitude": 103.81706},
            }
        ]
    },
    "items": [
        {
            "timestamp": "2026-12-08T22:15:00+08:00",
            "readings": [{"station_id": "S231", "value": 0.0}],
        }
    ],
}

PSI = {
    "region_metadata": [
        {"name": "north", "label_location": {"latitude": 1.418, "longitude": 103.82}},
        {"name": "central", "label_location": {"latitude": 1.357, "longitude": 103.82}},
    ],
    "items": [
        {
            "timestamp": "2026-12-08T22:00:00+08:00",
            "readings": {"psi_twenty_four_hourly": {"north": 45, "central": 56}},
        }
    ],
}

PM25 = {
    "region_metadata": [
        {"name": "north", "label_location": {"latitude": 1.418, "longitude": 103.82}},
        {"name": "central", "label_location": {"latitude": 1.357, "longitude": 103.82}},
    ],
    "items": [
        {
            "timestamp": "2026-12-08T22:00:00+08:00",
            "readings": {"pm25_one_hourly": {"north": 11, "central": 22}},
        }
    ],
}

UV = {
    "items": [
        {
            "timestamp": "2026-12-08T19:00:00+08:00",
            "index": [
                {"value": 0, "timestamp": "2026-12-08T19:00:00+08:00"},
                {"value": 9, "timestamp": "2026-12-08T14:00:00+08:00"},
            ],
        }
    ]
}

FORECAST_24H = {
    "items": [
        {
            "timestamp": "2026-12-08T18:44:00+08:00",
            "general": {
                "forecast": "Thundery Showers",
                "relative_humidity": {"high": 95, "low": 60},
                "temperature": {"high": 34, "low": 25},
                "wind": {
                    "direction": "NE",
                    "speed": {"high": 15, "low": 5},
                },
            },
            "periods": [
                {
                    "time": {
                        "start": "2026-12-08T18:00:00+08:00",
                        "end": "2026-12-09T06:00:00+08:00",
                    },
                    "regions": {"north": "Cloudy", "central": "Cloudy"},
                },
                {
                    "time": {
                        "start": "2026-12-09T06:00:00+08:00",
                        "end": "2026-12-09T12:00:00+08:00",
                    },
                    "regions": {"north": "Partly Cloudy (Day)", "central": "Cloudy"},
                },
                {
                    "time": {
                        "start": "2026-12-09T12:00:00+08:00",
                        "end": "2026-12-09T18:00:00+08:00",
                    },
                    "regions": {"north": "Thundery Showers", "central": "Cloudy"},
                },
            ],
        }
    ]
}

PAYLOADS = {
    "2-hour-weather-forecast": FORECAST_2H,
    "air-temperature": AIR_TEMPERATURE,
    "rainfall": RAINFALL,
    "psi": PSI,
    "pm25": PM25,
    "uv-index": UV,
    "24-hour-weather-forecast": FORECAST_24H,
}


def _weather_transport(calls: list[str], state: dict[str, bool]):
    def handler(request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        calls.append(name)
        if state.get("fail"):
            return httpx.Response(503, json={"error": "unavailable"})
        payload = PAYLOADS.get(name)
        if payload is None:
            return httpx.Response(404, json={"error": "not found"})
        return httpx.Response(200, json=payload)

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_weather_service_aggregates_nearest_area_and_cache():
    calls: list[str] = []
    state = {"fail": False}
    async with httpx.AsyncClient(
        transport=_weather_transport(calls, state)
    ) as client:
        service = WeatherService(client=client, cache_ttl_seconds=600)
        result = await service.get_overview(1.418, 103.839)

        assert result.available is True
        assert result.location.area == "Yishun"
        assert result.current is not None
        assert result.current.temperature_c == 28.5
        assert result.current.forecast == "Cloudy"
        assert result.current.forecast_zh == "多云"
        assert result.current.valid_until is not None
        assert result.rainfall_mm == 0.0
        assert result.air_quality is not None
        assert result.air_quality.region == "north"
        assert result.air_quality.psi_24h == 45
        assert result.air_quality.psi_level == "良好"
        assert result.air_quality.pm25_1h == 11
        assert result.uv is not None
        assert result.uv.value == 0
        assert result.uv.level == "低"
        assert result.today is not None
        assert result.today.temperature_high_c == 34
        assert result.today.wind_direction == "NE"
        assert [period.label for period in result.forecast_24h] == [
            "夜间",
            "上午",
            "下午",
        ]
        assert result.forecast_24h[-1].forecast_zh == "雷阵雨"
        assert result.cached is False

        calls_before = len(calls)
        cached = await service.get_overview(1.418, 103.839)
        assert cached.cached is True
        assert len(calls) == calls_before


@pytest.mark.asyncio
async def test_weather_service_returns_last_good_when_nea_fails():
    calls: list[str] = []
    state = {"fail": False}
    async with httpx.AsyncClient(
        transport=_weather_transport(calls, state)
    ) as client:
        service = WeatherService(client=client)
        first = await service.get_overview(1.418, 103.839)
        assert first.available is True

        service._cache.clear()
        state["fail"] = True
        stale = await service.get_overview(1.418, 103.839)

        assert stale.available is True
        assert stale.cached is True
        assert stale.stale is True
        assert stale.message == "天气服务暂不可用，显示上次数据"


@pytest.mark.asyncio
async def test_weather_service_reports_unavailable_without_cache():
    calls: list[str] = []
    state = {"fail": True}
    async with httpx.AsyncClient(
        transport=_weather_transport(calls, state)
    ) as client:
        service = WeatherService(client=client)
        result = await service.get_overview(1.418, 103.839)

    assert result.available is False
    assert result.current is None
    assert result.message == "天气数据暂不可用"
    assert len(calls) == 7


class _FakeWeatherService:
    async def get_overview(self, latitude: float, longitude: float) -> WeatherOverview:
        return WeatherOverview(
            available=True,
            location=WeatherLocation(
                area="Yishun",
                latitude=latitude,
                longitude=longitude,
            ),
            message=None,
        )


def test_weather_overview_api_returns_envelope(client, app):
    app.dependency_overrides[get_weather_service] = lambda: _FakeWeatherService()
    response = client.get(
        "/api/v1/weather/overview",
        params={"latitude": 1.418, "longitude": 103.839},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 0
    assert payload["data"]["available"] is True
    assert payload["data"]["location"]["area"] == "Yishun"


def test_weather_overview_api_validates_coordinates(client):
    response = client.get(
        "/api/v1/weather/overview",
        params={"latitude": 999, "longitude": 103.839},
    )

    assert response.status_code == 422
