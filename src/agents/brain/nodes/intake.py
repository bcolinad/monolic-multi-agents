"""Node: intake — Parse and validate the incoming research query.

Extracts the topic, validates input, sets up initial state.
"""

from __future__ import annotations

from typing import Any

import structlog
from langchain_core.messages import HumanMessage

from src.agents.brain.state import AgentState
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("intake")
async def intake(state: AgentState) -> dict[str, Any]:
    """Parse and validate the incoming research query.

    Extracts the research topic from the query and initializes
    iteration tracking. Routes to error if query is empty.

    Args:
        state: Current agent state.

    Returns:
        Updated state fields: topic, messages, iteration, error.
    """
    log = logger.bind(node="intake", session_id=state.get("session_id", ""))
    log.info("intake_started", query=state.get("query", "")[:100])

    query = state.get("query", "").strip()

    if not query:
        log.warning("empty_query")
        return {
            "error": "Empty research query provided",
            "topic": "",
        }

    topic = query
    log.info("intake_complete", topic=topic[:100])

    return {
        "topic": topic,
        "messages": [HumanMessage(content=query)],
        "iteration": 0,
        "max_iterations": state.get("max_iterations", 3),
        "error": None,
        "needs_more_info": False,
    }
