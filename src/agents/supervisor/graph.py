"""LangGraph StateGraph definition for the Supervisor Agent.

Deterministic routing (no LLM for routing decisions):
  Entry -> invoke_brain -> route -> invoke_voice -> route -> finalize -> END
                                    (deliver=false) -> finalize -> END
"""

from __future__ import annotations

import time
from typing import Any

import structlog
from langgraph.graph import END, StateGraph

from src.agents.registry import AgentRegistry
from src.agents.supervisor.state import SupervisorState
from src.observability.spans import traced_node
from src.services.agent_logger import log_agent_execution

logger = structlog.get_logger(__name__)


@traced_node("invoke_brain")
async def invoke_brain(state: SupervisorState) -> dict[str, Any]:
    """Invoke the Brain agent and collect results.

    Builds brain initial state from supervisor state, invokes the
    brain graph, measures duration, logs execution, and records stats.

    Args:
        state: Current supervisor state.

    Returns:
        Updated state with brain_result, agent_logs, current_agent.
    """
    log = logger.bind(node="invoke_brain", session_id=state.get("session_id", ""))
    log.info("invoking_brain")

    registry = AgentRegistry()
    brain = registry.get("brain")
    if brain is None:
        return {
            "error": "Brain agent not registered",
            "current_agent": "done",
        }

    brain_state: dict[str, Any] = {
        "query": state["query"],
        "user_id": state["user_id"],
        "session_id": state["session_id"],
        "llm_client_type": state["llm_client_type"],
        "llm_client_model_id": state["llm_client_model_id"],
        "llm_client_model_fallback_id": state.get("llm_client_model_fallback_id"),
        "messages": [],
        "topic": "",
        "retrieved_context": [],
        "temporal_facts": [],
        "user_context": {},
        "research_plan": {},
        "analysis": "",
        "analysis_feedback": "",
        "result": {},
        "error": None,
        "needs_more_info": False,
        "iteration": 0,
        "max_iterations": state.get("max_iterations", 3),
    }

    start = time.monotonic()
    status = "success"
    error_detail = None

    try:
        final_state = await brain.graph.ainvoke(brain_state)
        brain_result = final_state.get("result", {})

        if final_state.get("error"):
            status = "failed"
            error_detail = final_state["error"]
    except Exception as exc:
        log.error("brain_invocation_failed", error=str(exc))
        brain_result = {}
        status = "failed"
        error_detail = str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    registry.record_invocation("brain", duration_ms=duration_ms)

    log_entry = await log_agent_execution(
        session_id=state["session_id"],
        agent_name="brain",
        user_id=state["user_id"],
        input_summary=state["query"][:500],
        output_summary=str(brain_result.get("summary", ""))[:500],
        duration_ms=duration_ms,
        status=status,
        error_detail=error_detail,
    )

    deliver = state.get("deliver", True)
    next_agent = "voice" if deliver and status == "success" else "done"

    # Build routing decision explaining *why* the supervisor routed this way
    if status != "success":
        routing_reason = (
            f"Brain agent failed (status={status}). "
            f"Skipping Voice delivery. Error: {error_detail}"
        )
    elif deliver:
        routing_reason = (
            "Brain agent completed research successfully. "
            "Routing to Voice agent for delivery via Slack and Email "
            "because deliver=True was requested."
        )
    else:
        routing_reason = (
            "Brain agent completed research successfully. "
            "Skipping Voice agent because deliver=False was requested."
        )

    log.info("brain_complete", duration_ms=duration_ms, status=status, next_agent=next_agent)

    return {
        "brain_result": brain_result,
        "agent_logs": [log_entry],
        "routed_agents": ["brain"],
        "routing_decision": routing_reason,
        "current_agent": next_agent,
        "error": error_detail,
    }


@traced_node("invoke_voice")
async def invoke_voice(state: SupervisorState) -> dict[str, Any]:
    """Invoke the Voice agent for delivery.

    Builds voice initial state with brain_result, invokes the voice
    graph, measures duration, and logs execution.

    Args:
        state: Current supervisor state with brain_result.

    Returns:
        Updated state with voice_result, agent_logs, current_agent.
    """
    log = logger.bind(node="invoke_voice", session_id=state.get("session_id", ""))
    log.info("invoking_voice")

    registry = AgentRegistry()
    voice = registry.get("voice")
    if voice is None:
        return {
            "voice_result": {},
            "current_agent": "done",
            "agent_logs": [],
        }

    voice_state: dict[str, Any] = {
        "messages": [],
        "session_id": state["session_id"],
        "user_id": state["user_id"],
        "query": state.get("query", ""),
        "llm_client_type": state["llm_client_type"],
        "llm_client_model_id": state["llm_client_model_id"],
        "llm_client_model_fallback_id": state.get("llm_client_model_fallback_id"),
        "user_email": "",
        "slack_channel": "",
        "analysis_result": state.get("brain_result", {}),
        "slack_message": "",
        "email_body": "",
        "email_subject": "",
        "slack_delivered": False,
        "email_delivered": False,
        "slack_delivery_detail": "",
        "email_delivery_detail": "",
        "error": None,
    }

    start = time.monotonic()
    status = "success"
    error_detail = None

    try:
        final_state = await voice.graph.ainvoke(voice_state)
        voice_result = {
            "slack_delivered": final_state.get("slack_delivered", False),
            "email_delivered": final_state.get("email_delivered", False),
            "slack_detail": final_state.get("slack_delivery_detail", ""),
            "email_detail": final_state.get("email_delivery_detail", ""),
        }
    except Exception as exc:
        log.error("voice_invocation_failed", error=str(exc))
        voice_result = {
            "slack_delivered": False,
            "email_delivered": False,
            "slack_detail": str(exc),
            "email_detail": str(exc),
        }
        status = "failed"
        error_detail = str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    registry.record_invocation("voice", duration_ms=duration_ms)

    log_entry = await log_agent_execution(
        session_id=state["session_id"],
        agent_name="voice",
        user_id=state["user_id"],
        input_summary=str(state.get("brain_result", {}).get("summary", ""))[:500],
        output_summary=str(voice_result)[:500],
        duration_ms=duration_ms,
        status=status,
        error_detail=error_detail,
    )

    log.info("voice_complete", duration_ms=duration_ms, status=status)

    # Append voice to routed_agents list
    existing_routed = list(state.get("routed_agents", []))
    existing_routed.append("voice")

    return {
        "voice_result": voice_result,
        "agent_logs": [log_entry],
        "routed_agents": existing_routed,
        "current_agent": "done",
    }


@traced_node("finalize")
async def finalize(state: SupervisorState) -> dict[str, Any]:
    """Combine brain and voice results into final response state.

    Args:
        state: Current supervisor state with brain_result and voice_result.

    Returns:
        Final state (no changes needed — results are already in state).
    """
    log = logger.bind(node="finalize", session_id=state.get("session_id", ""))
    log.info(
        "supervisor_finalize",
        has_brain_result=bool(state.get("brain_result")),
        has_voice_result=bool(state.get("voice_result")),
    )
    return {"current_agent": "done"}


def _route(state: SupervisorState) -> str:
    """Deterministic routing based on current_agent field.

    Args:
        state: Current supervisor state.

    Returns:
        Next node name.
    """
    current = state.get("current_agent", "brain")
    if state.get("error") and current != "done":
        return "finalize"
    if current == "voice":
        return "invoke_voice"
    return "finalize"


def build_supervisor_graph() -> Any:
    """Build and compile the Supervisor Agent StateGraph.

    Returns:
        Compiled LangGraph StateGraph ready for invocation.
    """
    graph = StateGraph(SupervisorState)

    graph.add_node("invoke_brain", invoke_brain)
    graph.add_node("invoke_voice", invoke_voice)
    graph.add_node("finalize", finalize)

    graph.set_entry_point("invoke_brain")

    graph.add_conditional_edges(
        "invoke_brain",
        _route,
        {
            "invoke_voice": "invoke_voice",
            "finalize": "finalize",
        },
    )
    graph.add_edge("invoke_voice", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()
