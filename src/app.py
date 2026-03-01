"""FastAPI application entry point.

Configures the app, registers routes, middleware, and startup/shutdown events.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.api.middleware.auth import APIKeyMiddleware
from src.api.middleware.error_handler import register_error_handlers
from src.api.middleware.rate_limiter import limiter
from src.api.middleware.security_headers import SecurityHeadersMiddleware
from src.api.routes.health import router as health_router
from src.api.routes.models import router as models_router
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


_settings = get_settings()
_is_production = _settings.app_env == "production"

app = FastAPI(
    title="Research Analyst Agent",
    description="Single research agent that analyzes topics, retrieves knowledge, "
    "tracks fact evolution over time, and produces structured analysis.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
)

# Security middleware (outermost = first to execute)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(APIKeyMiddleware)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

# Instrument FastAPI with OpenTelemetry
instrument_fastapi_app(app, enabled=_settings.otel_enabled)

# Register error handlers
register_error_handlers(app)

# Register routes
app.include_router(health_router)
app.include_router(research_router)
app.include_router(models_router)
