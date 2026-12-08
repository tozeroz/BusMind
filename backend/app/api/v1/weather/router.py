from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.dependencies import get_weather_service
from app.core.api_response import ApiResponse, success_response
from app.services.weather_service import (
    DEFAULT_LATITUDE,
    DEFAULT_LONGITUDE,
    WeatherService,
)

router = APIRouter(prefix="/weather", tags=["Weather"])


@router.get(
    "/overview",
    response_model=ApiResponse,
    summary="新加坡 NEA 实时天气概览",
    description=(
        "聚合 data.gov.sg / NEA 的 2 小时分区预报、最近气象站气温、"
        "24 小时预报、降雨、PSI、PM2.5 和 UV。按传入经纬度匹配最近区域。"
        "结果在进程内缓存 10 分钟；NEA 不可用时返回上次成功数据。"
    ),
)
async def weather_overview(
    latitude: Annotated[
        float,
        Query(ge=-90, le=90, description="地图中心纬度"),
    ] = DEFAULT_LATITUDE,
    longitude: Annotated[
        float,
        Query(ge=-180, le=180, description="地图中心经度"),
    ] = DEFAULT_LONGITUDE,
    service: WeatherService = Depends(get_weather_service),
) -> ApiResponse:
    result = await service.get_overview(latitude=latitude, longitude=longitude)
    return success_response(result, "req_weather")
