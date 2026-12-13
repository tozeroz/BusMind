from __future__ import annotations

import asyncio
import logging
import math
from datetime import datetime
from time import monotonic
from typing import Any

import httpx

from app.schemas.weather import (
    WeatherAirQuality,
    WeatherCurrent,
    WeatherForecastPeriod,
    WeatherLocation,
    WeatherOverview,
    WeatherToday,
    WeatherUv,
)

logger = logging.getLogger(__name__)

DEFAULT_LATITUDE = 1.418
DEFAULT_LONGITUDE = 103.839
NEA_BASE_URL = "https://api.data.gov.sg/v1/environment"

_ENDPOINTS = {
    "forecast_2h": "2-hour-weather-forecast",
    "air_temperature": "air-temperature",
    "forecast_24h": "24-hour-weather-forecast",
    "rainfall": "rainfall",
    "psi": "psi",
    "pm25": "pm25",
    "uv": "uv-index",
}

_FORECAST_ZH = {
    "Cloudy": "多云",
    "Partly Cloudy (Day)": "局部多云",
    "Partly Cloudy (Night)": "局部多云",
    "Thundery Showers": "雷阵雨",
    "Light Rain": "小雨",
    "Moderate Rain": "中雨",
    "Heavy Rain": "大雨",
    "Showers": "阵雨",
    "Fair": "晴",
    "Fair (Day)": "晴",
    "Fair (Night)": "晴",
    "Hazy": "烟霾",
    "Mist": "薄雾",
    "Overcast": "阴",
    "Windy": "大风",
    "Sunny": "晴",
    "Clear": "晴",
    "Unknown": "未知",
}


def _forecast_zh(value: Any) -> str:
    text = str(value or "").strip()
    return _FORECAST_ZH.get(text, text or "未知")


def _as_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first_item(document: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(document, dict):
        return {}
    items = document.get("items")
    if isinstance(items, list) and items and isinstance(items[0], dict):
        return items[0]
    return {}


def _haversine_km(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    radius = 6371.0
    phi_a = math.radians(latitude_a)
    phi_b = math.radians(latitude_b)
    delta_phi = math.radians(latitude_b - latitude_a)
    delta_lambda = math.radians(longitude_b - longitude_a)
    value = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(value))


def _nearest(
    latitude: float,
    longitude: float,
    candidates: list[dict[str, Any]],
    *,
    latitude_key: str = "latitude",
    longitude_key: str = "longitude",
) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    best_distance = float("inf")
    for candidate in candidates:
        candidate_latitude = _number(candidate.get(latitude_key))
        candidate_longitude = _number(candidate.get(longitude_key))
        if candidate_latitude is None or candidate_longitude is None:
            continue
        distance = _haversine_km(
            latitude,
            longitude,
            candidate_latitude,
            candidate_longitude,
        )
        if distance < best_distance:
            best = candidate
            best_distance = distance
    return best


def _psi_level(value: float | None) -> str | None:
    if value is None:
        return None
    if value <= 50:
        return "良好"
    if value <= 100:
        return "中等"
    if value <= 200:
        return "不健康"
    if value <= 300:
        return "非常不健康"
    return "危险"


def _uv_level(value: float | None) -> str | None:
    if value is None:
        return None
    if value <= 2:
        return "低"
    if value <= 5:
        return "中等"
    if value <= 7:
        return "高"
    if value <= 10:
        return "很高"
    return "极高"


def _period_label(start: datetime | None) -> str:
    if start is None:
        return "时段"
    hour = start.hour
    if hour >= 18 or hour < 6:
        return "夜间"
    if hour < 12:
        return "上午"
    return "下午"


class WeatherService:
    """Aggregate NEA real-time weather endpoints into one page-friendly payload.

    The service is intentionally read-only and keeps a small process-local TTL
    cache so the home page does not hit data.gov.sg on every render.  A cached
    last-good response is returned when NEA is temporarily unavailable.
    """

    def __init__(
        self,
        *,
        client: httpx.AsyncClient | None = None,
        api_key: str | None = None,
        cache_ttl_seconds: float = 600.0,
        timeout_seconds: float = 6.0,
    ) -> None:
        self._client = client
        self._api_key = api_key or None
        self._cache_ttl_seconds = max(60.0, float(cache_ttl_seconds))
        self._timeout_seconds = max(1.0, float(timeout_seconds))
        self._cache: dict[tuple[float, float], tuple[float, WeatherOverview]] = {}
        self._last_good: dict[tuple[float, float], WeatherOverview] = {}

    async def get_overview(
        self,
        latitude: float = DEFAULT_LATITUDE,
        longitude: float = DEFAULT_LONGITUDE,
    ) -> WeatherOverview:
        key = (round(latitude, 3), round(longitude, 3))
        cached = self._cache.get(key)
        if cached is not None and cached[0] > monotonic():
            return cached[1].model_copy(update={"cached": True})

        if self._client is not None:
            return await self._get_with_client(self._client, key, latitude, longitude)

        client = await asyncio.to_thread(
            httpx.AsyncClient,
            timeout=self._timeout_seconds,
            headers=self._headers(),
        )
        async with client:
            return await self._get_with_client(client, key, latitude, longitude)

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": "BusMind/1.0"}
        if self._api_key:
            headers["x-api-key"] = self._api_key
        return headers

    async def _get_with_client(
        self,
        client: httpx.AsyncClient,
        key: tuple[float, float],
        latitude: float,
        longitude: float,
    ) -> WeatherOverview:
        documents = await self._fetch_documents(client)
        overview = self._build_overview(documents, latitude, longitude)
        if overview.available:
            self._cache[key] = (
                monotonic() + self._cache_ttl_seconds,
                overview,
            )
            self._last_good[key] = overview
            return overview

        stale = self._last_good.get(key)
        if stale is not None:
            return stale.model_copy(
                update={
                    "cached": True,
                    "stale": True,
                    "message": "天气服务暂不可用，显示上次数据",
                }
            )
        return overview

    async def _fetch_documents(
        self,
        client: httpx.AsyncClient,
    ) -> dict[str, dict[str, Any] | None]:
        async def fetch(name: str, path: str) -> tuple[str, dict[str, Any] | None]:
            try:
                response = await client.get(
                    f"{NEA_BASE_URL}/{path}",
                    headers=self._headers(),
                )
                response.raise_for_status()
                payload = response.json()
                return name, payload if isinstance(payload, dict) else None
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("NEA weather request failed path=%s: %s", path, exc)
                return name, None

        results = await asyncio.gather(
            *(fetch(name, path) for name, path in _ENDPOINTS.items())
        )
        return dict(results)

    def _build_overview(
        self,
        documents: dict[str, dict[str, Any] | None],
        latitude: float,
        longitude: float,
    ) -> WeatherOverview:
        forecast_document = documents.get("forecast_2h")
        temperature_document = documents.get("air_temperature")
        forecast_24h_document = documents.get("forecast_24h")
        rainfall_document = documents.get("rainfall")
        psi_document = documents.get("psi")
        pm25_document = documents.get("pm25")
        uv_document = documents.get("uv")

        forecast_item = _first_item(forecast_document)
        area_metadata = self._area_metadata(forecast_document)
        area = _nearest(latitude, longitude, area_metadata) or {}
        area_name = str(area.get("name") or "Singapore")
        forecast_value = self._forecast_for_area(forecast_item, area_name)

        temperature = self._temperature(temperature_document, latitude, longitude)
        rainfall = self._rainfall(rainfall_document, latitude, longitude)
        region = self._region(psi_document or pm25_document, latitude, longitude)
        psi_value = self._psi(psi_document, region)
        pm25_value = self._pm25(pm25_document, region)
        uv_value = self._uv(uv_document)
        today = self._today(forecast_24h_document)
        forecast_24h = self._forecast_24h(forecast_24h_document, region)

        observed_at = None
        if temperature is not None:
            observed_at = _as_datetime(temperature.get("observed_at"))
        if observed_at is None:
            observed_at = _as_datetime(forecast_item.get("update_timestamp"))
        valid_until = _as_datetime(
            (forecast_item.get("valid_period") or {}).get("end")
        )

        current = WeatherCurrent(
            temperature_c=_number(temperature.get("value")) if temperature else None,
            forecast=forecast_value,
            forecast_zh=_forecast_zh(forecast_value),
            observed_at=observed_at,
            valid_until=valid_until,
        )

        air_quality = WeatherAirQuality(
            region=region,
            psi_24h=psi_value,
            psi_level=_psi_level(psi_value),
            pm25_1h=pm25_value,
        )

        available = bool(forecast_item or temperature)
        return WeatherOverview(
            available=available,
            location=WeatherLocation(
                area=area_name,
                latitude=latitude,
                longitude=longitude,
            ),
            current=current if available else None,
            today=today,
            rainfall_mm=rainfall,
            air_quality=air_quality if region or psi_value is not None else None,
            uv=WeatherUv(value=uv_value, level=_uv_level(uv_value)),
            forecast_24h=forecast_24h,
            observed_at=observed_at,
            cached=False,
            stale=False,
            message=None if available else "天气数据暂不可用",
        )

    @staticmethod
    def _area_metadata(document: dict[str, Any] | None) -> list[dict[str, Any]]:
        if not isinstance(document, dict):
            return []
        metadata = document.get("area_metadata")
        if not isinstance(metadata, list):
            return []
        return [
            {
                "name": item.get("name"),
                "latitude": (item.get("label_location") or {}).get("latitude"),
                "longitude": (item.get("label_location") or {}).get("longitude"),
            }
            for item in metadata
            if isinstance(item, dict)
        ]

    @staticmethod
    def _forecast_for_area(item: dict[str, Any], area_name: str) -> str:
        forecasts = item.get("forecasts")
        if not isinstance(forecasts, list):
            return "Unknown"
        for forecast in forecasts:
            if isinstance(forecast, dict) and forecast.get("area") == area_name:
                return str(forecast.get("forecast") or "Unknown")
        return "Unknown"

    @staticmethod
    def _temperature(
        document: dict[str, Any] | None,
        latitude: float,
        longitude: float,
    ) -> dict[str, Any] | None:
        if not isinstance(document, dict):
            return None
        item = _first_item(document)
        readings = {
            reading.get("station_id"): reading.get("value")
            for reading in item.get("readings", [])
            if isinstance(reading, dict)
        }
        stations = []
        for station in (document.get("metadata") or {}).get("stations", []):
            if not isinstance(station, dict):
                continue
            location = station.get("location") or {}
            station_id = station.get("id")
            if station_id not in readings:
                continue
            stations.append(
                {
                    "id": station_id,
                    "latitude": location.get("latitude"),
                    "longitude": location.get("longitude"),
                    "value": readings[station_id],
                }
            )
        nearest = _nearest(latitude, longitude, stations)
        if nearest is None:
            return None
        return {
            "value": nearest.get("value"),
            "observed_at": item.get("timestamp"),
        }

    @staticmethod
    def _rainfall(
        document: dict[str, Any] | None,
        latitude: float,
        longitude: float,
    ) -> float | None:
        if not isinstance(document, dict):
            return None
        item = _first_item(document)
        readings = {
            reading.get("station_id"): reading.get("value")
            for reading in item.get("readings", [])
            if isinstance(reading, dict)
        }
        stations = []
        for station in (document.get("metadata") or {}).get("stations", []):
            if not isinstance(station, dict):
                continue
            location = station.get("location") or {}
            station_id = station.get("id")
            if station_id not in readings:
                continue
            stations.append(
                {
                    "id": station_id,
                    "latitude": location.get("latitude"),
                    "longitude": location.get("longitude"),
                    "value": readings[station_id],
                }
            )
        nearest = _nearest(latitude, longitude, stations)
        return _number(nearest.get("value")) if nearest else None

    @staticmethod
    def _region(
        document: dict[str, Any] | None,
        latitude: float,
        longitude: float,
    ) -> str | None:
        if not isinstance(document, dict):
            return None
        metadata = document.get("region_metadata")
        if not isinstance(metadata, list):
            return None
        candidates = [
            {
                "name": item.get("name"),
                "latitude": (item.get("label_location") or {}).get("latitude"),
                "longitude": (item.get("label_location") or {}).get("longitude"),
            }
            for item in metadata
            if isinstance(item, dict)
        ]
        nearest = _nearest(latitude, longitude, candidates)
        return str(nearest.get("name")) if nearest and nearest.get("name") else None

    @staticmethod
    def _psi(document: dict[str, Any] | None, region: str | None) -> float | None:
        if not region:
            return None
        item = _first_item(document)
        readings = (item.get("readings") or {}).get("psi_twenty_four_hourly") or {}
        return _number(readings.get(region))

    @staticmethod
    def _pm25(document: dict[str, Any] | None, region: str | None) -> float | None:
        if not region:
            return None
        item = _first_item(document)
        readings = (item.get("readings") or {}).get("pm25_one_hourly") or {}
        return _number(readings.get(region))

    @staticmethod
    def _uv(document: dict[str, Any] | None) -> float | None:
        item = _first_item(document)
        index = item.get("index")
        if not isinstance(index, list) or not index:
            return None
        latest = index[0] if isinstance(index[0], dict) else {}
        return _number(latest.get("value"))

    @staticmethod
    def _today(document: dict[str, Any] | None) -> WeatherToday | None:
        item = _first_item(document)
        general = item.get("general")
        if not isinstance(general, dict):
            return None
        temperature = general.get("temperature") or {}
        humidity = general.get("relative_humidity") or {}
        wind = general.get("wind") or {}
        speed = wind.get("speed") or {}
        return WeatherToday(
            temperature_high_c=_number(temperature.get("high")),
            temperature_low_c=_number(temperature.get("low")),
            humidity_high=_number(humidity.get("high")),
            humidity_low=_number(humidity.get("low")),
            wind_direction=str(wind.get("direction") or "") or None,
            wind_speed_high_kmh=_number(speed.get("high")),
            wind_speed_low_kmh=_number(speed.get("low")),
        )

    @staticmethod
    def _forecast_24h(
        document: dict[str, Any] | None,
        region: str | None,
    ) -> list[WeatherForecastPeriod]:
        item = _first_item(document)
        periods = item.get("periods")
        if not isinstance(periods, list):
            return []
        result: list[WeatherForecastPeriod] = []
        for period in periods:
            if not isinstance(period, dict):
                continue
            time = period.get("time") or {}
            start = _as_datetime(time.get("start"))
            end = _as_datetime(time.get("end"))
            regions = period.get("regions") or {}
            forecast = regions.get(region) if region else None
            if not forecast:
                general = item.get("general") or {}
                forecast = general.get("forecast")
            forecast_text = str(forecast or "Unknown")
            result.append(
                WeatherForecastPeriod(
                    label=_period_label(start),
                    forecast=forecast_text,
                    forecast_zh=_forecast_zh(forecast_text),
                    start=start,
                    end=end,
                )
            )
        return result
