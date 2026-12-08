from __future__ import annotations

from datetime import datetime

from app.schemas.common import StrictModel


class WeatherLocation(StrictModel):
    area: str
    latitude: float
    longitude: float


class WeatherCurrent(StrictModel):
    temperature_c: float | None = None
    forecast: str = "Unknown"
    forecast_zh: str = "未知"
    observed_at: datetime | None = None
    valid_until: datetime | None = None


class WeatherToday(StrictModel):
    temperature_high_c: float | None = None
    temperature_low_c: float | None = None
    humidity_high: float | None = None
    humidity_low: float | None = None
    wind_direction: str | None = None
    wind_speed_high_kmh: float | None = None
    wind_speed_low_kmh: float | None = None


class WeatherAirQuality(StrictModel):
    region: str | None = None
    psi_24h: float | None = None
    psi_level: str | None = None
    pm25_1h: float | None = None


class WeatherUv(StrictModel):
    value: float | None = None
    level: str | None = None


class WeatherForecastPeriod(StrictModel):
    label: str
    forecast: str
    forecast_zh: str
    start: datetime | None = None
    end: datetime | None = None


class WeatherOverview(StrictModel):
    available: bool
    location: WeatherLocation
    current: WeatherCurrent | None = None
    today: WeatherToday | None = None
    rainfall_mm: float | None = None
    air_quality: WeatherAirQuality | None = None
    uv: WeatherUv | None = None
    forecast_24h: list[WeatherForecastPeriod] = []
    source: str = "NEA/data.gov.sg"
    observed_at: datetime | None = None
    cached: bool = False
    stale: bool = False
    message: str | None = None
