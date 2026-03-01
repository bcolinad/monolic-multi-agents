"""Authentication API endpoints — login, token refresh, and logout."""

from __future__ import annotations

from datetime import UTC, datetime

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.api.auth.jwt_handler import (
    blacklist_token,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from src.api.auth.passwords import verify_password
from src.api.auth.repository import get_user_by_email
from src.api.auth.session import create_session, destroy_session, touch_session
from src.api.schemas.auth import LoginRequest, LogoutResponse, RefreshRequest, TokenResponse
from src.core.exceptions import AuthenticationError

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_bearer_scheme = HTTPBearer(auto_error=False)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT tokens",
)
async def login(body: LoginRequest) -> TokenResponse:
    """Authenticate with email and password, returns JWT tokens.

    Args:
        body: Login credentials.

    Returns:
        Access and refresh tokens.
    """
    user = get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["hashed_password"]):
        logger.warning("login_failed", email=body.email)
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid email or password", "code": "AUTH_INVALID_CREDENTIALS"},
        )

    access_token = create_access_token(user["user_id"], user["email"])
    refresh_token = create_refresh_token(user["user_id"], user["email"])

    await create_session(user["user_id"], user["email"])

    logger.info("login_success", user_id=user["user_id"])
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh JWT tokens",
)
async def refresh(body: RefreshRequest) -> TokenResponse:
    """Exchange a valid refresh token for new access and refresh tokens.

    Args:
        body: Refresh token.

    Returns:
        New access and refresh tokens.
    """
    try:
        payload = await decode_token(body.refresh_token)
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.to_dict()) from exc

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid token type", "code": "AUTH_INVALID_TOKEN_TYPE"},
        )

    user_id = payload["sub"]
    email = payload.get("email", "")

    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id, email)

    await touch_session(user_id)

    logger.info("token_refreshed", user_id=user_id)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Logout and revoke token",
)
async def logout(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> LogoutResponse:
    """Logout by blacklisting the current access token.

    Requires a valid Bearer token. The token's JTI is added to the Redis
    blacklist with a TTL equal to the remaining token lifetime.

    Args:
        request: The incoming HTTP request.
        credentials: Bearer token extracted by FastAPI.

    Returns:
        Confirmation message.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=401,
            detail={"error": "Missing Bearer token", "code": "AUTH_REQUIRED"},
        )

    try:
        payload = await decode_token(credentials.credentials)
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.to_dict()) from exc

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(
            status_code=400,
            detail={"error": "Token has no JTI claim", "code": "AUTH_NO_JTI"},
        )

    exp = payload.get("exp", 0)
    remaining_ttl = max(int(exp - datetime.now(UTC).timestamp()), 0)

    await blacklist_token(jti, remaining_ttl)

    user_id = payload.get("sub", "")
    if user_id:
        await destroy_session(user_id)

    logger.info("logout_success", user_id=user_id)
    return LogoutResponse(message="Logged out successfully")
