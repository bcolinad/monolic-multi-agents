"""Tool: query_temporal_facts — Time-range queries on fact evolution chains.

Backend: Redis sorted sets via ZRANGEBYSCORE.
Retry policy: max 2 retries, fail with structured error.
"""

from __future__ import annotations

import json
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


@traced_tool("query_temporal_facts")
@retry(
    retry=retry_if_exception_type(ConnectionError),
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=1, min=1, max=5),
    reraise=True,
)
async def _query_redis_sorted_set(
    redis_client: Any,
    key: str,
    min_score: float,
    max_score: float,
) -> list[dict[str, Any]]:
    """Query Redis sorted set with ZRANGEBYSCORE and retry logic."""
    raw_results = await redis_client.zrangebyscore(
        key,
        min=min_score,
        max=max_score,
        withscores=True,
    )
    facts = []
    for value, score in raw_results:
        try:
            data = json.loads(value) if isinstance(value, (str, bytes)) else value
            data["_score"] = score
            facts.append(data)
        except (json.JSONDecodeError, TypeError):
            logger.warning("malformed_fact_data", key=key, raw=str(value)[:100])
            continue
    return facts


@tool
async def query_temporal_facts(
    entity: str,
    start_timestamp: float,
    end_timestamp: float,
) -> list[dict[str, Any]]:
    """Query temporal facts for an entity within a time range.

    Uses Redis sorted sets (ZRANGEBYSCORE) to retrieve the evolution chain
    of facts for a given entity over time.

    Args:
        entity: The entity to query facts for (e.g., "AAPL", "GPT-4").
        start_timestamp: Start of time range (Unix timestamp).
        end_timestamp: End of time range (Unix timestamp).

    Returns:
        List of fact dicts ordered by time, each with bi-temporal metadata.
    """
    settings = get_settings()
    log = logger.bind(tool="query_temporal_facts", entity=entity)
    log.info("querying_temporal_facts", start=start_timestamp, end=end_timestamp)

    try:
        redis_client = get_redis_client()
        key = f"{settings.redis_facts_prefix}{entity}"
        facts = await _query_redis_sorted_set(redis_client, key, start_timestamp, end_timestamp)
        log.info("temporal_query_complete", fact_count=len(facts))
        return facts
    except ConnectionError as exc:
        log.error("redis_connection_failed", error=str(exc))
        raise AgentMemoryError(
            message="Temporal fact query failed after retries",
            code="REDIS_CONNECTION_ERROR",
            detail={"entity": entity},
        ) from exc
    except Exception as exc:
        log.error("temporal_query_failed", error=str(exc))
        raise AgentMemoryError(
            message=f"Temporal fact query failed: {exc}",
            code="TEMPORAL_QUERY_ERROR",
            detail={"entity": entity},
        ) from exc
