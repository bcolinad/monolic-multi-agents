"""LangGraph StateGraph definition for the Supervisor Agent.

LLM-powered intent classification routing:
  Entry -> classify_intent -> route_after_classify -> {
    invoke_brain -> route_after_brain -> {invoke_voice | finalize}
    invoke_voice -> finalize
    finalize (clarification / error)
  } -> END
"""

from __future__ import annotations

import json
import time
from typing import Any

import structlog
from langgraph.graph import END, StateGraph

from src.agents.registry import AgentRegistry
from src.agents.supervisor.prompts import CLASSIFY_INTENT_PROMPT
from src.agents.supervisor.state import SupervisorState
from src.integrations.llm import invoke_llm_with_fallback
from src.observability.spans import traced_node
from src.services.agent_logger import log_agent_execution

logger = structlog.get_logger(__name__)

_VALID_INTENTS = frozenset(
    {"research_only", "delivery_only", "research_and_delivery", "clarification_needed"}
)


@traced_node("classify_intent")
async def classify_intent(state: SupervisorState) -> dict[str, Any]:
    """Classify user intent via LLM and extract delivery details.

    Uses invoke_llm_with_fallback with the CLASSIFY_INTENT_PROMPT to
    determine routing and extract email/channel from the query.

    Args:
        state: Current supervisor state.

    Returns:
        Updated state with intent, extracted_email, extracted_slack_channel,
        clarification_needed, and routing_decision.
    """
    log = logger.bind(node="classify_intent", session_id=state.get("session_id", ""))
    log.info("classify_intent_started")

    try:
        response = await invoke_llm_with_fallback(
            prompt=CLASSIFY_INTENT_PROMPT,
            invoke_kwargs={"query": state["query"]},
            client_type=state["llm_client_type"],
            model_id=state["llm_client_model_id"],
            fallback_model_id=state.get("llm_client_model_fallback_id"),
            session_id=state.get("session_id", ""),
            user_id=state.get("user_id", ""),
        )

        raw = response.content if hasattr(response, "content") else str(response)
        parsed = json.loads(raw)

        intent = parsed.get("intent", "research_only")
        if intent not in _VALID_INTENTS:
            intent = "research_only"

        extracted_email = parsed.get("email", "")
        extracted_slack_channel = parsed.get("slack_channel", "")
        delivery_channels = parsed.get("delivery_channels", [])
        if not isinstance(delivery_channels, list):
            delivery_channels = []
        # Normalize to lowercase valid values only
        delivery_channels = [ch for ch in (str(c).lower() for c in delivery_channels) if ch in ("slack", "email")]
        clarification = parsed.get("clarification", "")

        # If intent requires delivery but no destination is available, request clarification
        if intent == "delivery_only" and not extracted_email and not extracted_slack_channel:
            intent = "clarification_needed"
            clarification = (
                "You asked to send/deliver results, but no email address or "
                "Slack channel was specified. Please include a recipient "
                "(e.g., user@example.com or #channel-name)."
            )

        routing_reason = (
            f"Intent classified as '{intent}'. "
            f"Extracted email: '{extracted_email}', "
            f"Slack channel: '{extracted_slack_channel}', "
            f"Delivery channels: {delivery_channels}."
        )

        log.info(
            "classify_intent_complete",
            intent=intent,
            extracted_email=extracted_email,
            extracted_slack_channel=extracted_slack_channel,
            delivery_channels=delivery_channels,
        )

        return {
            "intent": intent,
            "extracted_email": extracted_email,
            "extracted_slack_channel": extracted_slack_channel,
            "delivery_channels": delivery_channels,
            "clarification_needed": clarification,
            "routing_decision": routing_reason,
        }
    except Exception as exc:
        log.error("classify_intent_failed", error=str(exc))
        return {
            "intent": "research_only",
            "extracted_email": "",
            "extracted_slack_channel": "",
            "delivery_channels": [],
            "clarification_needed": "",
            "routing_decision": f"Intent classification failed ({exc}); defaulting to research_only.",
            "error": str(exc),
        }


def _needs_delivery(state: SupervisorState) -> bool:
    """Check if delivery is requested based on delivery_channels or destinations.

    Returns True when the user explicitly requested delivery channels
    OR when an email/slack destination was extracted, regardless of
    the LLM's intent classification.
    """
    if state.get("delivery_channels"):
        return True
    return bool(state.get("extracted_email") or state.get("extracted_slack_channel"))


def _route_after_classify(state: SupervisorState) -> str:
    """Route based on classified intent.

    Uses delivery_channels as a safety net: if the LLM extracted
    delivery destinations, Voice will always be invoked even when
    the intent field doesn't say so.

    Args:
        state: Current supervisor state with intent field.

    Returns:
        Next node name.
    """
    intent = state.get("intent", "research_only")

    if intent == "clarification_needed":
        return "finalize"
    if intent == "delivery_only":
        # Delivery-only: skip brain, go straight to voice
        if _needs_delivery(state):
            return "invoke_voice"
        return "finalize"
    # research_only and research_and_delivery both start with brain
    return "invoke_brain"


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

    intent = state.get("intent", "research_only")
    needs_voice = intent == "research_and_delivery" or _needs_delivery(state)

    if status != "success":
        next_agent = "done"
        routing_reason = (
            f"Brain agent failed (status={status}). "
            f"Skipping Voice delivery. Error: {error_detail}"
        )
    elif needs_voice:
        next_agent = "voice"
        routing_reason = (
            "Brain agent completed research successfully. "
            "Routing to Voice agent for delivery "
            f"(intent={intent}, delivery_channels={state.get('delivery_channels', [])})."
        )
    else:
        next_agent = "done"
        routing_reason = (
            "Brain agent completed research successfully. "
            "No delivery requested (intent=research_only)."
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


def _route_after_brain(state: SupervisorState) -> str:
    """Route after brain execution based on intent.

    Args:
        state: Current supervisor state.

    Returns:
        Next node name.
    """
    current = state.get("current_agent", "done")
    if state.get("error") and current != "done":
        return "finalize"
    if current == "voice":
        return "invoke_voice"
    return "finalize"


@traced_node("invoke_voice")
async def invoke_voice(state: SupervisorState) -> dict[str, Any]:
    """Invoke the Voice agent for delivery.

    Builds voice initial state with brain_result and extracted delivery
    details, invokes the voice graph, measures duration, and logs execution.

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

    # Determine which delivery channels to use based on LLM classification.
    # If delivery_channels is explicitly set, use it. Otherwise default to
    # both channels (backward-compatible with delivery_only intent).
    delivery_channels = state.get("delivery_channels", [])
    if delivery_channels:
        send_slack = "slack" in delivery_channels
        send_email = "email" in delivery_channels
    else:
        # No explicit preference — enable channels that have a destination
        send_slack = bool(state.get("extracted_slack_channel"))
        send_email = bool(state.get("extracted_email"))

    voice_state: dict[str, Any] = {
        "messages": [],
        "session_id": state["session_id"],
        "user_id": state["user_id"],
        "query": state.get("query", ""),
        "llm_client_type": state["llm_client_type"],
        "llm_client_model_id": state["llm_client_model_id"],
        "llm_client_model_fallback_id": state.get("llm_client_model_fallback_id"),
        "user_email": state.get("extracted_email", ""),
        "slack_channel": state.get("extracted_slack_channel", ""),
        "send_slack": send_slack,
        "send_email": send_email,
        "analysis_result": state.get("brain_result", {}),
        "slack_message": "",
        "slack_blocks": [],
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
        Final state (no changes needed -- results are already in state).
    """
    log = logger.bind(node="finalize", session_id=state.get("session_id", ""))
    log.info(
        "supervisor_finalize",
        has_brain_result=bool(state.get("brain_result")),
        has_voice_result=bool(state.get("voice_result")),
    )
    return {"current_agent": "done"}


def build_supervisor_graph() -> Any:
    """Build and compile the Supervisor Agent StateGraph.

    Returns:
        Compiled LangGraph StateGraph ready for invocation.
    """
    graph = StateGraph(SupervisorState)

    graph.add_node("classify_intent", classify_intent)
    graph.add_node("invoke_brain", invoke_brain)
    graph.add_node("invoke_voice", invoke_voice)
    graph.add_node("finalize", finalize)

    graph.set_entry_point("classify_intent")

    graph.add_conditional_edges(
        "classify_intent",
        _route_after_classify,
        {
            "invoke_brain": "invoke_brain",
            "invoke_voice": "invoke_voice",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "invoke_brain",
        _route_after_brain,
        {
            "invoke_voice": "invoke_voice",
            "finalize": "finalize",
        },
    )
    graph.add_edge("invoke_voice", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()
