"""FastAPI application entry point.

Configures the app, registers routes, middleware, and startup/shutdown events.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import Depends, FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.agents.base import AgentMetadata
from src.agents.brain.graph import build_brain_graph
from src.agents.registry import AgentRegistry
from src.agents.supervisor.graph import build_supervisor_graph
from src.agents.voice.graph import build_voice_graph
from src.api.auth.dependencies import get_current_user
from src.api.middleware.auth import APIKeyMiddleware
from src.api.middleware.error_handler import register_error_handlers
from src.api.middleware.rate_limiter import limiter
from src.api.middleware.security_headers import SecurityHeadersMiddleware
from src.api.routes.agents import router as agents_router
from src.api.routes.auth import router as auth_router
from src.api.routes.conversations import router as conversations_router
from src.api.routes.costs import router as costs_router
from src.api.routes.health import router as health_router
from src.api.routes.models import router as models_router
from src.api.routes.research import router as research_router
from src.api.routes.self_improvement import router as self_improvement_router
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

    # Register agents
    try:

        registry = AgentRegistry()
        registry.register(
            AgentMetadata(name="brain", description="Research & analysis agent", model_id="configurable"),
            build_brain_graph(),
        )
        registry.register(
            AgentMetadata(name="voice", description="Delivery & formatting agent", model_id=settings.voice_model_id),
            build_voice_graph(),
        )
        registry.register(
            AgentMetadata(name="supervisor", description="Orchestrator agent", model_id="configurable"),
            build_supervisor_graph(),
        )
        logger.info("agents_registered", count=len(registry.list_active()))
    except Exception as exc:
        logger.warning("agent_registration_failed", error=str(exc))

    # Seed admin user from env vars if configured
    if settings.admin_email and settings.admin_password:
        try:
            from src.api.auth.passwords import hash_password
            from src.api.auth.repository import create_user, get_user_by_email

            existing = get_user_by_email(settings.admin_email)
            if not existing:
                from ulid import ULID

                create_user(str(ULID()), settings.admin_email, hash_password(settings.admin_password))
                logger.info("admin_user_seeded", email=settings.admin_email)
            else:
                logger.debug("admin_user_already_exists", email=settings.admin_email)
        except Exception as exc:
            logger.warning("admin_user_seed_failed", error=str(exc))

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
_auth_deps = [Depends(get_current_user)]
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(research_router, dependencies=_auth_deps)
app.include_router(agents_router, dependencies=_auth_deps)
app.include_router(models_router, dependencies=_auth_deps)
app.include_router(self_improvement_router, dependencies=_auth_deps)
app.include_router(conversations_router, dependencies=_auth_deps)
app.include_router(costs_router, dependencies=_auth_deps)
