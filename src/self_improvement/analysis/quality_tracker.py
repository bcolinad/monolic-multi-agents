"""Redis sorted sets for quality metric snapshots over time."""

from __future__ import annotations

import json
import time
from typing import Any

import structlog

from src.integrations.redis import get_redis_client

logger = structlog.get_logger(__name__)

_QUALITY_KEY_PREFIX = "quality:"


async def record_quality_snapshot(
    prompt_name: str,
    scores: dict[str, float],
) -> None:
    """Record a quality snapshot as a Redis sorted set entry.

    Uses timestamp as the score for time-range queries via ZRANGEBYSCORE.
    """
    redis = get_redis_client()
    key = f"{_QUALITY_KEY_PREFIX}{prompt_name}"
    now = time.time()
    payload = json.dumps({**scores, "timestamp": now})
    try:
        await redis.zadd(key, {payload: now})
        logger.debug("quality_snapshot_recorded", prompt_name=prompt_name)
    except Exception as exc:
        logger.warning("quality_snapshot_record_failed", error=str(exc))


async def get_quality_history(
    prompt_name: str,
    hours: int = 24,
) -> list[dict[str, Any]]:
    """Retrieve quality snapshots for a prompt within a time window."""
    redis = get_redis_client()
    key = f"{_QUALITY_KEY_PREFIX}{prompt_name}"
    now = time.time()
    start = now - (hours * 3600)
    try:
        entries: list[str] = await redis.zrangebyscore(key, min=start, max=now)
        return [json.loads(entry) for entry in entries]
    except Exception as exc:
        logger.warning("quality_history_query_failed", error=str(exc))
        return []
