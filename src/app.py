"""FastAPI application entry point.

Configures the app, registers routes, middleware, and startup/shutdown events.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from src.api.middleware.error_handler import register_error_handlers
from src.api.routes.health import router as health_router
from src.api.routes.research import router as research_router
from src.config import get_settings
from src.integrations.redis import get_redis_client
from src.observability.logging import configure_logging
from src.observability.telemetry import configure_otel, instrument_fastapi_app, shutdown_otel

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: startup and shutdown hooks."""
    settings = get_settings()
    configure_logging(settings.app_log_level, settings.app_env)
    configure_otel(settings)
    logger.info(
        "application_starting",
        env=settings.app_env,
        debug=settings.app_debug,
    )

    # Initialize integrations on startup
    try:
        redis_client = get_redis_client()
        await redis_client.ping()
        logger.info("redis_connected")
    except Exception as exc:
        logger.warning("redis_connection_failed_on_startup", error=str(exc))

    yield

    # Cleanup on shutdown
    logger.info("application_shutting_down")
    try:
        redis_client = get_redis_client()
        await redis_client.aclose()
    except Exception as exc:
        logger.debug("redis_close_error_on_shutdown", error=str(exc))
    shutdown_otel()


app = FastAPI(
    title="Research Analyst Agent",
    description="Single research agent that analyzes topics, retrieves knowledge, "
    "tracks fact evolution over time, and produces structured analysis.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Instrument FastAPI with OpenTelemetry
instrument_fastapi_app(app, enabled=get_settings().otel_enabled)

# Register error handlers
register_error_handlers(app)

# Register routes
app.include_router(health_router)
app.include_router(research_router)
