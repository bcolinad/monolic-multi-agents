"""Redis integration — async client for temporal facts, cache, and streams.

Uses redis-py async client with hiredis for performance.
"""

from __future__ import annotations

import redis.asyncio as aioredis
import structlog

from src.config import get_settings

logger = structlog.get_logger(__name__)

_redis_client: aioredis.Redis | None = None


def get_redis_client() -> aioredis.Redis:
    """Return a singleton async Redis client.

    Creates the client on first call, reuses on subsequent calls.

    Returns:
        Async Redis client connected to the configured Redis URL.
    """
    global _redis_client

    if _redis_client is None:
        settings = get_settings()
        _redis_client = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            retry_on_timeout=True,
        )
        logger.info("redis_client_initialized", url=settings.redis_url.split("@")[-1])

    return _redis_client


async def close_redis_client() -> None:
    """Close the Redis client connection."""
    global _redis_client

    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("redis_client_closed")
