"""Weather context bridge for the AI assistant.

The weather module already talks to NEA (data.gov.sg) and caches the result.
The assistant only needs a small, stable summary:

* it must never be treated as a route fact (it is context, not evidence for
  ETA / 客载 / 体验分);
* it carries ``source`` / ``observed_at`` / ``stale`` so the answer can state
  how fresh the data is;
* when the provider is missing or unavailable the assistant degrades to a
  short "拿不到天气" message instead of inventing values.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

DEFAULT_SOURCE = "NEA/data.gov.sg"


def _iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


def summarize_overview(overview: Any) -> dict[str, Any] | None:
    """Convert a ``WeatherOverview`` into a JSON-safe summary."""

    if overview is None or not getattr(overview, "available", False):
        return None

    current = getattr(overview, "current", None)
    today = getattr(overview, "today", None)
    location = getattr(overview, "location", None)
    uv = getattr(overview, "uv", None)

    return {
        "available": True,
        "area": getattr(location, "area", None),
        "condition": getattr(current, "forecast_zh", None) or getattr(current, "forecast", None),
        "temperature_c": getattr(current, "temperature_c", None),
        "temperature_high_c": getattr(today, "temperature_high_c", None),
        "temperature_low_c": getattr(today, "temperature_low_c", None),
        "rainfall_mm": getattr(overview, "rainfall_mm", None),
        "uv_level": getattr(uv, "level", None),
        "source": getattr(overview, "source", None) or DEFAULT_SOURCE,
        "observed_at": _iso(getattr(overview, "observed_at", None)),
        "stale": bool(getattr(overview, "stale", False)),
    }


def _is_rainy(summary: dict[str, Any]) -> bool:
    condition = str(summary.get("condition") or "")
    rainfall = summary.get("rainfall_mm")
    return any(word in condition for word in ("雨", "阵雨", "雷")) or bool(rainfall and rainfall > 0)


def _is_hot(summary: dict[str, Any]) -> bool:
    high = summary.get("temperature_high_c") or summary.get("temperature_c")
    return bool(high and float(high) >= 32)


def build_weather_answer(summary: dict[str, Any]) -> str:
    """Deterministic weather answer with travel advice."""

    area = summary.get("area") or "当前区域"
    condition = summary.get("condition") or "未知天气"
    temperature = summary.get("temperature_c")
    high = summary.get("temperature_high_c")
    low = summary.get("temperature_low_c")
    uv_level = summary.get("uv_level")
    rainfall = summary.get("rainfall_mm")

    parts = [f"{area}现在{condition}"]
    if temperature is not None:
        parts.append(f"气温约 {float(temperature):.0f}°C")
    if high is not None and low is not None:
        parts.append(f"今天最高 {float(high):.0f}°C、最低 {float(low):.0f}°C")
    elif high is not None:
        parts.append(f"今天最高约 {float(high):.0f}°C")
    if uv_level:
        parts.append(f"紫外线等级：{uv_level}")
    lines = ["，".join(parts) + "。"]

    if _is_rainy(summary):
        advice = "有降雨，出门建议带伞，并预留 5–10 分钟步行时间；站台等车注意地面湿滑。"
        if rainfall:
            advice += f"当前降雨量约 {float(rainfall):.1f} mm。"
    elif _is_hot(summary):
        advice = "气温偏高，建议避开正午步行，多带水；优先选择步行较少的方案。"
    else:
        advice = "天气对出行影响不大，按正常时间出发即可。"
    lines.append(advice)

    freshness = "（缓存数据，可能不是最新）" if summary.get("stale") else ""
    observed = summary.get("observed_at")
    if observed:
        lines.append(f"数据来源：{summary.get('source')}，采集时间 {observed}{freshness}。")
    else:
        lines.append(f"数据来源：{summary.get('source')}{freshness}。")
    lines.append("如果要结合天气挑路线，告诉我起点和终点，我会优先考虑步行更少的方案。")
    return "\n".join(lines)


def build_weather_reminder(summary: dict[str, Any]) -> str | None:
    """Short reminder attached to route answers when weather matters."""

    if _is_rainy(summary):
        return "当前有降雨，步行段建议带伞并预留时间"
    if _is_hot(summary):
        return "当前气温偏高，步行段注意补水"
    return None
