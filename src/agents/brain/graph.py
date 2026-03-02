"""LangGraph StateGraph definition for the Research Agent.

Flow: intake -> research -> retrieve_context -> analyze -> [needs_more_info?] -> format_output -> deliver
                                                              |-> (loop back to research)

Error handling: any node exception sets state["error"] and routes to error_handler.
"""

from __future__ import annotations

from typing import Any

import structlog
from langgraph.graph import END, StateGraph

from src.agents.brain.nodes.analyze import analyze
from src.agents.brain.nodes.deliver import deliver
from src.agents.brain.nodes.format_output import format_output
from src.agents.brain.nodes.intake import intake
from src.agents.brain.nodes.research import research
from src.agents.brain.nodes.retrieve_context import retrieve_context
from src.agents.brain.state import AgentState
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("error_handler")
async def error_handler(state: AgentState) -> dict[str, Any]:
    """Handle errors from any node.

    Logs the error and produces a minimal result so the graph
    never crashes without output.
    """
    log = logger.bind(node="error_handler", session_id=state.get("session_id", ""))
    error = state.get("error", "Unknown error")
    log.error("graph_error_handled", error=error)

    return {
        "result": {
            "summary": f"Analysis could not be completed: {error}",
            "key_findings": [],
            "temporal_changes": [],
            "confidence": 0.0,
            "sources": [],
            "topic": state.get("topic", ""),
            "generated_at": None,
        },
    }


def _should_continue_research(state: AgentState) -> str:
    """Decide whether to loop back for more research or proceed to formatting.

    Returns:
        "research" if more info needed and under iteration limit,
        "format_output" otherwise.
    """
    if state.get("error"):
        return "error_handler"
    if state.get("needs_more_info", False) and state.get("iteration", 0) < state.get("max_iterations", 3):
        return "research"
    return "format_output"


def _check_intake_error(state: AgentState) -> str:
    """Check if intake produced an error."""
    if state.get("error"):
        return "error_handler"
    return "research"


def build_brain_graph() -> Any:
    """Build and compile the Research Agent (Brain) StateGraph.

    Returns:
        Compiled LangGraph StateGraph ready for invocation.
    """
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("intake", intake)
    graph.add_node("research", research)
    graph.add_node("retrieve_context", retrieve_context)
    graph.add_node("analyze", analyze)
    graph.add_node("format_output", format_output)
    graph.add_node("deliver", deliver)
    graph.add_node("error_handler", error_handler)

    # Set entry point
    graph.set_entry_point("intake")

    # Edges
    graph.add_conditional_edges(
        "intake",
        _check_intake_error,
        {"research": "research", "error_handler": "error_handler"},
    )
    graph.add_edge("research", "retrieve_context")
    graph.add_edge("retrieve_context", "analyze")
    graph.add_conditional_edges(
        "analyze",
        _should_continue_research,
        {
            "research": "research",
            "format_output": "format_output",
            "error_handler": "error_handler",
        },
    )
    graph.add_edge("format_output", "deliver")
    graph.add_edge("deliver", END)
    graph.add_edge("error_handler", END)

    return graph.compile()
