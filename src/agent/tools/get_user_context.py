"""Tool: get_user_context — Retrieve user preferences and past query summaries.

Backend: dict / Redis cache.
"""

from __future__ import annotations

import json
from typing import Any

import structlog
from langchain_core.tools import tool
from opentelemetry import trace

from src.core.types import UserContext
from src.integrations.redis import get_redis_client

logger = structlog.get_logger(__name__)


@tool
async def get_user_context(user_id: str) -> dict[str, Any]:
    """Retrieve user context for personalization.

    Returns user preferences and past query summaries from the memory store.
    Falls back to defaults for unknown users.

    Args:
        user_id: The unique user identifier.

    Returns:
        Dict with user_id, preferences, and past_queries.
    """
    log = logger.bind(tool="get_user_context", user_id=user_id)
    log.info("retrieving_user_context")

    tracer = trace.get_tracer("research-analyst-agent", "1.0.0")
    with tracer.start_as_current_span("agent.tool.get_user_context") as span:
        span.set_attribute("agent.tool.name", "get_user_context")

        try:
            redis_client = get_redis_client()
            cached = await redis_client.get(f"user_context:{user_id}")
            if cached:
                context = UserContext.model_validate(json.loads(cached))
                log.info("user_context_found", source="cache")
                return context.model_dump()
        except Exception as exc:
            log.warning("user_context_cache_miss", error=str(exc))

        # Return default context for unknown users
        default_context = UserContext(
            user_id=user_id,
            preferences={},
            past_queries=[],
        )
        log.info("user_context_default", user_id=user_id)
        return default_context.model_dump()
