"""API key authentication middleware.

Validates ``X-API-Key`` header on all requests except public paths.
Passes through requests with ``Authorization: Bearer`` header so that
FastAPI ``Depends(get_current_user)`` can validate JWT tokens directly.
Authentication is disabled when neither ``api_key`` nor ``jwt_secret_key``
is configured (backward compatibility for local development).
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
        "/api/v1/auth/login",
    }
)


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Validate X-API-Key header using constant-time comparison (OWASP A02)."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()

        # Auth disabled when neither API key nor JWT is configured
        if not settings.api_key and not settings.jwt_secret_key:
            return await call_next(request)

        # Allow public paths through without auth
        if request.url.path in _PUBLIC_PATHS:
            return await call_next(request)

        # Pass through Bearer tokens — JWT validation happens in Depends(get_current_user)
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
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
