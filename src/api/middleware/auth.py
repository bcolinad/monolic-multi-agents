"""API key authentication middleware.

Validates ``X-API-Key`` header on all requests except public paths.
Authentication is disabled when ``settings.api_key`` is empty (backward
compatibility for local development).
"""

from __future__ import annotations

import hmac

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from src.config import get_settings

logger = structlog.get_logger(__name__)

_PUBLIC_PATHS: frozenset[str] = frozenset(
    {
        "/health",
        "/api/v1/health",
        "/",
        "/openapi.json",
        "/docs",
        "/redoc",
    }
)


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Validate X-API-Key header using constant-time comparison (OWASP A02)."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()

        # Auth disabled when no API key is configured
        if not settings.api_key:
            return await call_next(request)

        # Allow public paths through without auth
        if request.url.path in _PUBLIC_PATHS:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")

        if not api_key:
            logger.warning("auth_missing_api_key", path=request.url.path)
            return JSONResponse(
                status_code=401,
                content={"error": "Missing API key", "code": "AUTH_MISSING_KEY"},
            )

        if not hmac.compare_digest(api_key, settings.api_key):
            logger.warning("auth_invalid_api_key", path=request.url.path)
            return JSONResponse(
                status_code=403,
                content={"error": "Invalid API key", "code": "AUTH_INVALID_KEY"},
            )

        return await call_next(request)
