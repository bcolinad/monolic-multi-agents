"""JWT token creation, decoding, and blacklist management."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
import structlog

from src.config import get_settings
from src.core.exceptions import AuthenticationError
from src.integrations.redis import get_redis_client

logger = structlog.get_logger(__name__)


def create_access_token(user_id: str, email: str) -> str:
    """Create a signed JWT access token.

    Args:
        user_id: The user's unique identifier.
        email: The user's email address.

    Returns:
        Encoded JWT string.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "type": "access",
        "jti": uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: str, email: str) -> str:
    """Create a signed JWT refresh token.

    Args:
        user_id: The user's unique identifier.
        email: The user's email address.

    Returns:
        Encoded JWT string.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "type": "refresh",
        "jti": uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_refresh_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


async def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token.

    Checks the blacklist after successful JWT validation.

    Args:
        token: The encoded JWT string.

    Returns:
        Decoded payload dictionary.

    Raises:
        AuthenticationError: If the token is expired, invalid, revoked, or malformed.
    """
    settings = get_settings()
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError(
            message="Token has expired",
            code="AUTH_TOKEN_EXPIRED",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError(
            message="Invalid token",
            code="AUTH_TOKEN_INVALID",
        ) from exc

    jti = payload.get("jti")
    if jti and await is_token_blacklisted(jti):
        raise AuthenticationError(
            message="Token has been revoked",
            code="AUTH_TOKEN_REVOKED",
        )

    return payload


async def blacklist_token(jti: str, remaining_ttl: int) -> None:
    """Add a token JTI to the Redis blacklist.

    Args:
        jti: The JWT ID claim value.
        remaining_ttl: Seconds until the token expires (used as Redis TTL).
    """
    if remaining_ttl <= 0:
        return

    settings = get_settings()
    key = f"{settings.redis_jwt_blacklist_prefix}{jti}"
    redis = get_redis_client()
    await redis.setex(key, remaining_ttl, "1")
    logger.info("token_blacklisted", jti=jti, ttl=remaining_ttl)


async def is_token_blacklisted(jti: str) -> bool:
    """Check if a token JTI is in the blacklist.

    Args:
        jti: The JWT ID claim value.

    Returns:
        True if the token is blacklisted, False otherwise.
    """
    settings = get_settings()
    key = f"{settings.redis_jwt_blacklist_prefix}{jti}"
    redis = get_redis_client()
    return bool(await redis.exists(key))
