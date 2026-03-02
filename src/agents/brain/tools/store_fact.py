"""Tool: store_fact — Store a fact with bi-temporal metadata.

Backend: Redis sorted sets + Streams for audit trail.
Retry policy: max 2 retries, fail with structured error.
"""

from __future__ import annotations

import json
import time
from typing import Any

import structlog
from langchain_core.tools import tool
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.config import get_settings
from src.core.exceptions import MemoryError as AgentMemoryError
from src.integrations.redis import get_redis_client
from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@traced_tool("store_fact")
@retry(
    retry=retry_if_exception_type(ConnectionError),
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=1, min=1, max=5),
    reraise=True,
)
async def _store_to_redis(
    redis_client: Any,
    key: str,
    stream_name: str,
    fact_data: dict[str, Any],
    score: float,
) -> None:
    """Store fact in Redis sorted set and publish to audit stream."""
    serialized = json.dumps(fact_data, default=str)
    await redis_client.zadd(key, {serialized: score})
    await redis_client.xadd(
        stream_name,
        {
            "entity": fact_data["entity"],
            "attribute": fact_data["attribute"],
            "value": fact_data["value"],
            "recorded_at": str(fact_data["recorded_at"]),
            "action": "store",
        },
    )


@tool
async def store_fact(
    entity: str,
    attribute: str,
    value: str,
    valid_from: float,
    valid_to: float | None = None,
    source: str = "",
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Store a fact with bi-temporal metadata in Redis.

    Stores the fact in a sorted set keyed by entity, with the valid_from
    timestamp as the score. Also publishes an audit event to Redis Streams.

    Args:
        entity: The entity this fact is about (e.g., "AAPL").
        attribute: The attribute being recorded (e.g., "market_cap").
        value: The fact value.
        valid_from: Unix timestamp when this fact became valid.
        valid_to: Unix timestamp when this fact was superseded (None if current).
        source: Source of this fact.
        supersedes: ID of the fact this one supersedes.

    Returns:
        Dict confirming the stored fact with full metadata.
    """
    settings = get_settings()
    log = logger.bind(tool="store_fact", entity=entity, attribute=attribute)
    log.info("storing_fact")

    recorded_at = time.time()
    fact_data: dict[str, Any] = {
        "entity": entity,
        "attribute": attribute,
        "value": value,
        "valid_from": valid_from,
        "valid_to": valid_to,
        "recorded_at": recorded_at,
        "source": source,
        "supersedes": supersedes,
    }

    try:
        redis_client = get_redis_client()
        key = f"{settings.redis_facts_prefix}{entity}"
        await _store_to_redis(
            redis_client,
            key,
            settings.redis_stream_name,
            fact_data,
            valid_from,
        )
        log.info("fact_stored", entity=entity, attribute=attribute)
        return {"status": "stored", "fact": fact_data}
    except ConnectionError as exc:
        log.error("redis_connection_failed", error=str(exc))
        raise AgentMemoryError(
            message="Fact storage failed after retries",
            code="REDIS_CONNECTION_ERROR",
            detail={"entity": entity, "attribute": attribute},
        ) from exc
    except Exception as exc:
        log.error("store_fact_failed", error=str(exc))
        raise AgentMemoryError(
            message=f"Fact storage failed: {exc}",
            code="STORE_FACT_ERROR",
            detail={"entity": entity, "attribute": attribute},
        ) from exc
