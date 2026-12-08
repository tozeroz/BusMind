from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path
import sys
import threading
from time import monotonic

# Make repository-level packages available for both direct Uvicorn and start.py.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from app.api import router as api_router
from app.core.config import settings
from app.core.exception_handlers import register_intelligence_exception_handlers
from app.db.schema_check import validate_database_schema
from app.db.session import engine
from app.models import Base
from app.services.scheduler_service import get_default_scheduler

logger = logging.getLogger(__name__)


def _configure_app_logging() -> None:
    """Ensure application INFO logs (cold-start timings) reach the console.

    Uvicorn only configures its own ``uvicorn.*`` loggers, so ``app.*`` INFO
    records would otherwise be dropped by Python's last-resort handler.
    """

    app_logger = logging.getLogger("app")
    app_logger.setLevel(logging.INFO)
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(levelname)s:     %(name)s - %(message)s")
        )
        app_logger.addHandler(handler)

# Built once at import time for authenticated, on-demand refreshes; the factory
# returns a no-op scheduler when ``LTA_ACCOUNT_KEY`` is not configured.
_refresh_scheduler = get_default_scheduler()


def _warm_predictors() -> None:
    """Warm optional predictor imports and the route scoring model.

    Importing these modules loads their model artifacts.  Doing it during
    startup keeps the first recommendation request from paying that cost; a
    missing/incompatible artifact is only logged (rule fallbacks still work).
    """

    from app.core.intelligence_settings import settings as ai_settings
    from app.services.model_adapter import OptionalPredictor

    for label, dotted_path in (
        ("eta", ai_settings.eta_predictor_path),
        ("load", ai_settings.load_predictor_path),
    ):
        started = monotonic()
        try:
            resolved = OptionalPredictor(dotted_path).warm()
            logger.info(
                "predictor prewarm label=%s resolved=%s elapsed_ms=%.1f",
                label,
                resolved,
                (monotonic() - started) * 1000,
            )
        except Exception as exc:  # pragma: no cover - depends on model artifacts
            logger.warning(
                "predictor prewarm label=%s failed after %.1f ms: %s",
                label,
                (monotonic() - started) * 1000,
                exc,
            )

    started = monotonic()
    try:
        from algorithm.model.register import get_route_scoring_model

        model = get_route_scoring_model()
        logger.info(
            "route scoring model prewarm model=%s elapsed_ms=%.1f",
            type(model).__name__,
            (monotonic() - started) * 1000,
        )
    except Exception as exc:  # pragma: no cover - depends on model artifacts
        logger.warning(
            "route scoring model prewarm failed after %.1f ms: %s",
            (monotonic() - started) * 1000,
            exc,
        )


def _start_transit_graph_prewarm() -> threading.Thread:
    """Build the transit graph snapshot and load model artifacts in the background.

    Both steps take seconds on the full dataset, so they must never block
    startup: this runs on a daemon thread, opens its own DB session, and only
    logs a warning when the database is unavailable.
    """

    def _warm() -> None:
        started = monotonic()
        try:
            # Imported lazily so importing a health check does not load the
            # routing stack (and its model dependencies) eagerly.
            from app.services.recommend_service.transit_graph import (
                warm_transit_graph_cache,
            )

            warm_transit_graph_cache()
            logger.info(
                "Transit graph prewarm finished in %.1f ms",
                (monotonic() - started) * 1000,
            )
        except Exception as exc:  # pragma: no cover - depends on live database
            logger.warning(
                "Transit graph prewarm skipped after %.1f ms: %s",
                (monotonic() - started) * 1000,
                exc,
            )

        _warm_predictors()

    thread = threading.Thread(
        target=_warm,
        name="transit-graph-prewarm",
        daemon=True,
    )
    thread.start()
    return thread


@asynccontextmanager
async def lifespan(_: FastAPI):
    _configure_app_logging()

    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)

    if settings.VALIDATE_DB_SCHEMA_ON_STARTUP:
        issues = validate_database_schema(engine)
        if issues:
            details = "; ".join(
                f"{item.object_name}: {item.issue}"
                for item in issues
            )
            raise RuntimeError(
                f"Database schema validation failed: {details}"
            )

        logger.info("Database schema validation passed")

    await _refresh_scheduler.start()

    if settings.WARM_TRANSIT_GRAPH_ON_STARTUP:
        _start_transit_graph_prewarm()

    try:
        yield
    finally:
        await _refresh_scheduler.stop()


app = FastAPI(
    title="BusMind API",
    description="公交智能调度系统 API",
    version="1.2.0",
    lifespan=lifespan,
)

register_intelligence_exception_handlers(app)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOW_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    max_age=600,
)
app.include_router(api_router)


@app.get("/", tags=["健康检查"])
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "message": "BusMind API is running",
    }
