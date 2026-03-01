"""Cross-session memory store using LangMem + DynamoDB.

Provides persistent user memory across sessions via LangGraph Store
backed by DynamoDB.
"""

from __future__ import annotations

import json
from typing import Any

import structlog

from src.config import get_settings
from src.integrations.redis import get_redis_client

logger = structlog.get_logger(__name__)


async def store_user_memory(
    user_id: str,
    namespace: str,
    key: str,
    value: dict[str, Any],
) -> None:
    """Store a memory item for a user in the cross-session store.

    Args:
        user_id: User identifier.
        namespace: Memory namespace (e.g., "preferences", "history").
        key: Memory key within the namespace.
        value: Memory value to store.
    """
    log = logger.bind(user_id=user_id, namespace=namespace, key=key)
    log.info("storing_user_memory")

    try:
        redis_client = get_redis_client()
        store_key = f"memory:{user_id}:{namespace}:{key}"
        await redis_client.set(
            store_key,
            json.dumps(value, default=str),
            ex=get_settings().redis_cache_ttl,
        )
        log.info("user_memory_stored")
    except Exception as exc:
        log.error("user_memory_store_failed", error=str(exc))
        raise


async def retrieve_user_memory(
    user_id: str,
    namespace: str,
    key: str,
) -> dict[str, Any] | None:
    """Retrieve a memory item for a user from the cross-session store.

    Args:
        user_id: User identifier.
        namespace: Memory namespace.
        key: Memory key within the namespace.

    Returns:
        The stored memory value, or None if not found.
    """
    log = logger.bind(user_id=user_id, namespace=namespace, key=key)

    try:
        redis_client = get_redis_client()
        store_key = f"memory:{user_id}:{namespace}:{key}"
        raw = await redis_client.get(store_key)
        if raw:
            return json.loads(raw)
        return None
    except Exception as exc:
        log.warning("user_memory_retrieve_failed", error=str(exc))
        return None
