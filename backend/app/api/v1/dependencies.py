from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends
from fastapi.params import Depends as DependsMarker
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.core.intelligence_settings import settings
from app.db.session import SessionLocal
from app.services.ai_service import AiTravelService
from app.services.eta_service import EtaService
from app.services.intelligence_gateway import get_intelligence_gateway
from app.services.intelligence_gateway_mysql import MySQLTransitGateway
from app.services.load_service import PassengerLoadService
from app.services.lta_service import LtaDataMallClient, LtaDataMallConfig
from app.services.collector_service.service import LtaCollectorService
from app.services.recommend_service import (
    RecommendationService,
    TravelExperienceService,
    WalkingTimeService,
)
from app.services.sync_service.service import CacheSyncService
from app.services.simulation_service import (
    SimulationService,
    simulation_state_store,
)
from app.services.weather_service import WeatherService


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_transit_gateway(db: Session = Depends(get_db)) -> MySQLTransitGateway:
    return MySQLTransitGateway(db)


def get_eta_service(
    gateway: MySQLTransitGateway = Depends(get_transit_gateway),
) -> EtaService:
    return EtaService(gateway)


def get_load_service(
    gateway: MySQLTransitGateway = Depends(get_transit_gateway),
) -> PassengerLoadService:
    return PassengerLoadService(gateway)


def get_experience_service() -> TravelExperienceService:
    return TravelExperienceService()


def get_walking_service(
    gateway: MySQLTransitGateway = Depends(get_transit_gateway),
) -> WalkingTimeService:
    return WalkingTimeService(gateway)


def get_recommendation_service(
    gateway: MySQLTransitGateway = Depends(get_transit_gateway),
) -> RecommendationService:
    if isinstance(gateway, DependsMarker):
        gateway = get_intelligence_gateway()
    return RecommendationService(
        gateway=gateway,
        eta_service=EtaService(gateway),
        load_service=PassengerLoadService(gateway),
        experience_service=TravelExperienceService(),
    )


def get_ai_service(
    recommendation_service: RecommendationService = Depends(get_recommendation_service),
) -> AiTravelService:
    if isinstance(recommendation_service, DependsMarker):
        recommendation_service = get_recommendation_service()
    return AiTravelService(
        recommendation_service,
        weather_provider=get_weather_service().get_overview,
        history_provider=load_user_query_history,
    )


def load_user_query_history(user_id: int, limit: int = 60) -> list[dict[str, object]]:
    """Read the user's recent route selections for read-time personalisation.

    Uses its own short-lived session so the AI dependency graph stays unchanged
    (the profile itself is cached for five minutes in the AI service).
    """

    from app.models.user import QueryHistory
    from app.services.ai_feedback import FEEDBACK_QUERY_TYPE
    from app.services.user_service import FAVORITE_QUERY_TYPE

    db = SessionLocal()
    try:
        rows = (
            db.query(QueryHistory)
            .filter(
                QueryHistory.user_id == user_id,
                QueryHistory.query_type.notin_([FAVORITE_QUERY_TYPE, FEEDBACK_QUERY_TYPE]),
            )
            .order_by(QueryHistory.created_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "selected_route_id": row.selected_route_id,
                "origin_name": row.origin_name,
                "destination_name": row.destination_name,
                "created_at": row.created_at,
            }
            for row in rows
        ]
    finally:
        db.close()


_weather_service: WeatherService | None = None


def get_weather_service() -> WeatherService:
    """Return a process-wide weather service so its TTL cache is shared."""
    global _weather_service
    if _weather_service is None:
        _weather_service = WeatherService(
            api_key=app_settings.DATA_GOV_SG_API_KEY or None,
            cache_ttl_seconds=app_settings.WEATHER_CACHE_TTL_SECONDS,
            timeout_seconds=app_settings.WEATHER_TIMEOUT_SECONDS,
        )
    return _weather_service


def get_lta_client() -> LtaDataMallClient | None:
    if not settings.lta_account_key:
        return None
    return LtaDataMallClient(
        LtaDataMallConfig(
            account_key=settings.lta_account_key,
            base_url=settings.lta_base_url,
            timeout_seconds=settings.lta_timeout_seconds,
        )
    )


def get_lta_collector_service() -> LtaCollectorService | None:
    lta_client = get_lta_client()
    if lta_client is None:
        return None
    return LtaCollectorService(lta_client)


def get_cache_sync_service() -> CacheSyncService:
    return CacheSyncService()


def get_simulation_service(
    gateway: MySQLTransitGateway = Depends(get_transit_gateway),
) -> SimulationService:
    return SimulationService(
        gateway=gateway,
        store=simulation_state_store,
        lta_client=get_lta_client(),
    )
