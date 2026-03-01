"""Node: retrieve_context — Fetch relevant context from knowledge base and temporal store.

Calls search_knowledge_base and query_temporal_facts tools,
plus get_user_context for personalization.
"""

from __future__ import annotations

import time
from typing import Any

import structlog

from src.agent.state import AgentState
from src.agent.tools.get_user_context import get_user_context
from src.agent.tools.query_temporal_facts import query_temporal_facts
from src.agent.tools.search_knowledge_base import search_knowledge_base
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("retrieve_context")
async def retrieve_context(state: AgentState) -> dict[str, Any]:
    """Retrieve relevant context from all memory stores.

    Calls three tools in parallel:
    - search_knowledge_base: semantic search over documents
    - query_temporal_facts: time-range fact queries
    - get_user_context: user preferences

    Args:
        state: Current agent state.

    Returns:
        Updated state with retrieved_context, temporal_facts, user_context.
    """
    log = logger.bind(node="retrieve_context", session_id=state.get("session_id", ""))
    log.info("retrieve_context_started")

    start_time = time.monotonic()
    topic = state.get("topic", "")
    user_id = state.get("user_id", "anonymous")

    retrieved_context: list[dict[str, Any]] = []
    temporal_facts: list[dict[str, Any]] = []
    user_context: dict[str, Any] = {}

    # Search knowledge base
    try:
        kb_results = await search_knowledge_base.ainvoke({"query": topic, "top_k": 5})
        retrieved_context = kb_results if isinstance(kb_results, list) else []
        log.info("knowledge_base_retrieved", count=len(retrieved_context))
    except Exception as exc:
        log.warning("knowledge_base_search_failed", error=str(exc))

    # Query temporal facts
    try:
        now = time.time()
        one_year_ago = now - (365 * 24 * 3600)
        facts = await query_temporal_facts.ainvoke(
            {"entity": topic, "start_timestamp": one_year_ago, "end_timestamp": now}
        )
        temporal_facts = facts if isinstance(facts, list) else []
        log.info("temporal_facts_retrieved", count=len(temporal_facts))
    except Exception as exc:
        log.warning("temporal_facts_query_failed", error=str(exc))

    # Get user context
    try:
        ctx = await get_user_context.ainvoke({"user_id": user_id})
        user_context = ctx if isinstance(ctx, dict) else {}
        log.info("user_context_retrieved")
    except Exception as exc:
        log.warning("user_context_retrieval_failed", error=str(exc))

    duration_ms = (time.monotonic() - start_time) * 1000
    log.info("retrieve_context_complete", duration_ms=round(duration_ms, 2))

    return {
        "retrieved_context": retrieved_context,
        "temporal_facts": temporal_facts,
        "user_context": user_context,
        "error": None,
    }
