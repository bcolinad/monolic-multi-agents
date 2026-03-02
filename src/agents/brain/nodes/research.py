"""Node: research — Use LLM to plan and execute research strategy.

Calls the configured LLM provider to determine what information is needed
and which tools to invoke for the given topic.
"""

from __future__ import annotations

import json
import time
from typing import Any

import structlog
from langchain_core.messages import AIMessage

from src.agents.brain.prompts import RESEARCH_PROMPT
from src.agents.brain.state import AgentState
from src.agents.brain.utils import strip_markdown_fences
from src.core.exceptions import LLMProviderError
from src.integrations.llm import invoke_llm_with_fallback
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


def _build_feedback_section(state: AgentState) -> str:
    """Build the feedback section for the research prompt.

    If the analyze node flagged needs_more_info, include its feedback
    so the research node can refine its plan.
    """
    feedback = state.get("analysis_feedback", "")
    if not feedback:
        return ""
    return f"\n\nPrevious analysis feedback — address these gaps in your new research plan:\n{feedback}"


@traced_node("research")
async def research(state: AgentState) -> dict[str, Any]:
    """Plan research strategy using the LLM.

    Calls ChatBedrock to generate a research plan based on the topic.
    Increments the iteration counter.

    Args:
        state: Current agent state.

    Returns:
        Updated state with research plan and incremented iteration.
    """
    log = logger.bind(
        node="research",
        session_id=state.get("session_id", ""),
        iteration=state.get("iteration", 0),
    )
    log.info("research_started", topic=state.get("topic", "")[:100])

    start_time = time.monotonic()

    client_type = state.get("llm_client_type", "bedrock")
    model_id = state.get("llm_client_model_id", "")
    topic = state.get("topic", "")

    try:
        feedback_section = _build_feedback_section(state)
        fallback_model_id = state.get("llm_client_model_fallback_id")
        response = await invoke_llm_with_fallback(
            prompt=RESEARCH_PROMPT,
            invoke_kwargs={"topic": topic, "feedback_section": feedback_section},
            client_type=client_type,
            model_id=model_id,
            fallback_model_id=fallback_model_id,
            session_id=state.get("session_id", ""),
            user_id=state.get("user_id", ""),
        )
        duration_ms = (time.monotonic() - start_time) * 1000

        raw_content = response.content if isinstance(response.content, str) else str(response.content)
        cleaned_content = strip_markdown_fences(raw_content)

        # Parse into structured research plan; fallback to topic-only plan
        try:
            research_plan = json.loads(cleaned_content)
        except json.JSONDecodeError:
            log.warning("research_plan_not_json, using fallback")
            research_plan = {"search_queries": [topic]}

        # Ensure search_queries always exists
        if "search_queries" not in research_plan or not research_plan["search_queries"]:
            research_plan["search_queries"] = [topic]

        log.info(
            "research_complete",
            duration_ms=round(duration_ms, 2),
            num_queries=len(research_plan.get("search_queries", [])),
        )

        return {
            "messages": [AIMessage(content=cleaned_content)],
            "research_plan": research_plan,
            "iteration": state.get("iteration", 0) + 1,
            "error": None,
        }
    except LLMProviderError:
        raise
    except Exception as exc:
        duration_ms = (time.monotonic() - start_time) * 1000
        log.error("research_failed", error=str(exc), duration_ms=round(duration_ms, 2))
        raise LLMProviderError(
            message=f"Research LLM call failed: {exc}",
            code="LLM_RESEARCH_ERROR",
            detail={"topic": state.get("topic", "")[:100], "provider": client_type},
        ) from exc
