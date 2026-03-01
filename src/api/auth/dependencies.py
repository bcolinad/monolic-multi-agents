"""FastAPI authentication dependencies — dual JWT + API key auth."""

from __future__ import annotations

import hmac
from typing import Any

import structlog
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.api.auth.jwt_handler import decode_token
from src.api.auth.session import touch_session
from src.config import get_settings
from src.core.exceptions import AuthenticationError

logger = structlog.get_logger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict[str, Any]:
    """Resolve the current user from JWT Bearer token or X-API-Key header.

    Checks JWT first, then falls back to X-API-Key. If neither
    ``jwt_secret_key`` nor ``api_key`` is configured, authentication is
    disabled and a placeholder user is returned.

    Results are cached in ``request.state`` so router-level and endpoint-level
    dependency invocations don't trigger double validation.

    Args:
        request: The incoming HTTP request.
        credentials: Optional Bearer token extracted by FastAPI.

    Returns:
        Dict with at least ``user_id`` and ``email`` keys.

    Raises:
        HTTPException: 401 if no valid credentials are provided.
    """
    if hasattr(request.state, "current_user"):
        return request.state.current_user  # type: ignore[no-any-return]

    settings = get_settings()

    # Auth disabled when neither JWT nor API key is configured
    if not settings.jwt_secret_key and not settings.api_key:
        user: dict[str, Any] = {"user_id": "anonymous", "email": ""}
        request.state.current_user = user
        return user

    # 1. Try JWT Bearer token
    if credentials and credentials.credentials:
        try:
            payload = await decode_token(credentials.credentials)
            user = {"user_id": payload["sub"], "email": payload.get("email", "")}
            request.state.current_user = user
            try:
                await touch_session(user["user_id"])
            except Exception:
                logger.debug("session_touch_failed", user_id=user["user_id"])
            return user
        except AuthenticationError as exc:
            raise HTTPException(status_code=401, detail=exc.to_dict()) from exc

    # 2. Fallback to X-API-Key
    api_key = request.headers.get("X-API-Key")
    if api_key and settings.api_key and hmac.compare_digest(api_key, settings.api_key):
        user = {"user_id": "api-key-user", "email": ""}
        request.state.current_user = user
        return user

    raise HTTPException(
        status_code=401,
        detail={"error": "Missing or invalid credentials", "code": "AUTH_REQUIRED"},
    )
