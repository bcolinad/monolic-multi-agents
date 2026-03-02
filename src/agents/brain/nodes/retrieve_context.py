"""Node: retrieve_context — Fetch relevant context from knowledge base and temporal store.

Calls search_knowledge_base and query_temporal_facts tools,
plus get_user_context for personalization. Uses search_queries from the
research_plan to issue multiple targeted searches.
"""

from __future__ import annotations

import time
from typing import Any

import structlog

from src.agents.brain.state import AgentState
from src.agents.brain.tools.get_user_context import get_user_context
from src.agents.brain.tools.query_temporal_facts import query_temporal_facts
from src.agents.brain.tools.search_knowledge_base import search_knowledge_base
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


def _deduplicate_docs(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate retrieved documents by content."""
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for doc in docs:
        content = doc.get("content", "")
        if content not in seen:
            seen.add(content)
            unique.append(doc)
    return unique


@traced_node("retrieve_context")
async def retrieve_context(state: AgentState) -> dict[str, Any]:
    """Retrieve relevant context from all memory stores.

    Uses search_queries from research_plan for targeted knowledge base
    searches, and entities_to_track for entity-specific temporal queries.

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
    research_plan = state.get("research_plan", {})

    # Extract search queries from research plan; fall back to topic
    search_queries: list[str] = research_plan.get("search_queries", [])
    if not search_queries:
        search_queries = [topic] if topic else []

    # Extract entities to track from research plan
    entities_to_track: list[str] = research_plan.get("entities_to_track", [])

    retrieved_context: list[dict[str, Any]] = []
    temporal_facts: list[dict[str, Any]] = []
    user_context: dict[str, Any] = {}

    # Search knowledge base with each query
    for query in search_queries:
        try:
            kb_results = await search_knowledge_base.ainvoke({"query": query, "top_k": 3})
            if isinstance(kb_results, list):
                retrieved_context.extend(kb_results)
        except Exception as exc:
            log.warning("knowledge_base_search_failed", error=str(exc), query=query[:100])

    retrieved_context = _deduplicate_docs(retrieved_context)
    log.info("knowledge_base_retrieved", count=len(retrieved_context))

    # Query temporal facts for each entity (or fall back to topic)
    fact_entities = entities_to_track if entities_to_track else ([topic] if topic else [])
    now = time.time()
    one_year_ago = now - (365 * 24 * 3600)

    for entity in fact_entities:
        try:
            facts = await query_temporal_facts.ainvoke(
                {"entity": entity, "start_timestamp": one_year_ago, "end_timestamp": now}
            )
            if isinstance(facts, list):
                temporal_facts.extend(facts)
        except Exception as exc:
            log.warning("temporal_facts_query_failed", error=str(exc), entity=entity[:100])

    log.info("temporal_facts_retrieved", count=len(temporal_facts))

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
