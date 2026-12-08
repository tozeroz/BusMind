from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path
import sys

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

# Built once at import time for authenticated, on-demand refreshes; the factory
# returns a no-op scheduler when ``LTA_ACCOUNT_KEY`` is not configured.
_refresh_scheduler = get_default_scheduler()


@asynccontextmanager
async def lifespan(_: FastAPI):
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
