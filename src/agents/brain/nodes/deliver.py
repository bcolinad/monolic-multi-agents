"""Node: deliver — Delivery placeholder (delegated to Voice agent).

In the multi-agent system, actual delivery is handled by the Voice agent.
This node is a pass-through that logs delegation.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.agents.brain.state import AgentState
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("deliver")
async def deliver(state: AgentState) -> dict[str, Any]:
    """Pass-through delivery node.

    In the multi-agent architecture, actual delivery (Email/Slack MCP)
    is delegated to the Voice agent by the Supervisor. This node simply
    logs that delegation and returns cleanly.

    Args:
        state: Current agent state with result dict.

    Returns:
        State with no error.
    """
    log = logger.bind(node="deliver", session_id=state.get("session_id", ""))
    log.info("delivery_delegated_to_voice")
    return {"error": None}
