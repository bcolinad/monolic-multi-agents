"""LangGraph StateGraph definition for the Voice Agent.

Flow: prepare_delivery -> deliver_slack -> deliver_email -> confirm_delivery -> END

Sequential flow with fail-open delivery nodes.
"""

from __future__ import annotations

from typing import Any

import structlog
from langgraph.graph import END, StateGraph

from src.agents.voice.nodes.confirm_delivery import confirm_delivery
from src.agents.voice.nodes.deliver_email import deliver_email
from src.agents.voice.nodes.deliver_slack import deliver_slack
from src.agents.voice.nodes.prepare_delivery import prepare_delivery
from src.agents.voice.state import VoiceState
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("voice_error_handler")
async def voice_error_handler(state: VoiceState) -> dict[str, Any]:
    """Handle unexpected errors in the Voice graph."""
    log = logger.bind(node="voice_error_handler", session_id=state.get("session_id", ""))
    error = state.get("error", "Unknown voice error")
    log.error("voice_graph_error", error=error)
    return {
        "slack_delivered": False,
        "email_delivered": False,
        "slack_delivery_detail": f"Error: {error}",
        "email_delivery_detail": f"Error: {error}",
    }


def build_voice_graph() -> Any:
    """Build and compile the Voice Agent StateGraph.

    Returns:
        Compiled LangGraph StateGraph ready for invocation.
    """
    graph = StateGraph(VoiceState)

    graph.add_node("prepare_delivery", prepare_delivery)
    graph.add_node("deliver_slack", deliver_slack)
    graph.add_node("deliver_email", deliver_email)
    graph.add_node("confirm_delivery", confirm_delivery)
    graph.add_node("error_handler", voice_error_handler)

    graph.set_entry_point("prepare_delivery")

    graph.add_edge("prepare_delivery", "deliver_slack")
    graph.add_edge("deliver_slack", "deliver_email")
    graph.add_edge("deliver_email", "confirm_delivery")
    graph.add_edge("confirm_delivery", END)
    graph.add_edge("error_handler", END)

    return graph.compile()
