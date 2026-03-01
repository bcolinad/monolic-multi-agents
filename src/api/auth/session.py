"""Redis-backed session store for authenticated users.

Stores session metadata as Redis hashes with TTL matching the JWT
access token lifetime.
"""

from __future__ import annotations

import time
from typing import Any

import structlog

from src.config import get_settings
from src.integrations.redis import get_redis_client

logger = structlog.get_logger(__name__)


def _session_key(user_id: str) -> str:
    """Build the Redis key for a user session."""
    settings = get_settings()
    return f"{settings.redis_session_prefix}{user_id}"


async def create_session(user_id: str, email: str) -> None:
    """Create a new session hash in Redis.

    Args:
        user_id: The authenticated user's ID.
        email: The authenticated user's email.
    """
    settings = get_settings()
    redis = get_redis_client()
    key = _session_key(user_id)
    now = str(time.time())

    await redis.hset(  # type: ignore[misc]
        key,
        mapping={
            "user_id": user_id,
            "email": email,
            "login_at": now,
            "last_active_at": now,
        },
    )
    ttl = settings.jwt_access_token_expire_minutes * 60
    await redis.expire(key, ttl)
    logger.info("session_created", user_id=user_id)


async def touch_session(user_id: str) -> None:
    """Update last_active_at and refresh TTL.

    Args:
        user_id: The authenticated user's ID.
    """
    settings = get_settings()
    redis = get_redis_client()
    key = _session_key(user_id)

    exists = await redis.exists(key)
    if not exists:
        return

    await redis.hset(key, "last_active_at", str(time.time()))  # type: ignore[misc]
    ttl = settings.jwt_access_token_expire_minutes * 60
    await redis.expire(key, ttl)


async def get_session(user_id: str) -> dict[str, Any] | None:
    """Retrieve session data from Redis.

    Args:
        user_id: The authenticated user's ID.

    Returns:
        Session dict or None if no session exists.
    """
    redis = get_redis_client()
    key = _session_key(user_id)
    data: dict[str, Any] = await redis.hgetall(key)  # type: ignore[misc]
    return data if data else None


async def destroy_session(user_id: str) -> None:
    """Delete the session hash from Redis.

    Args:
        user_id: The authenticated user's ID.
    """
    redis = get_redis_client()
    key = _session_key(user_id)
    await redis.delete(key)
    logger.info("session_destroyed", user_id=user_id)
