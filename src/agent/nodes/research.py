"""Node: research — Use LLM to plan and execute research strategy.

Calls ChatBedrock to determine what information is needed and which
tools to invoke for the given topic.
"""

from __future__ import annotations

import time
from typing import Any

import structlog
from langchain_core.messages import AIMessage

from src.agent.prompts import RESEARCH_PROMPT
from src.agent.state import AgentState
from src.core.exceptions import BedrockError
from src.integrations.bedrock import get_llm
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("research")
async def research(state: AgentState) -> dict[str, Any]:
    """Plan research strategy using the LLM.

    Calls ChatBedrock to generate a research plan based on the topic.
    Increments the iteration counter.

    Args:
        state: Current agent state.

    Returns:
        Updated state with research plan in messages and incremented iteration.
    """
    log = logger.bind(
        node="research",
        session_id=state.get("session_id", ""),
        iteration=state.get("iteration", 0),
    )
    log.info("research_started", topic=state.get("topic", "")[:100])

    start_time = time.monotonic()

    try:
        llm = get_llm()
        chain = RESEARCH_PROMPT | llm
        response = await chain.ainvoke({"messages": state.get("messages", [])})
        duration_ms = (time.monotonic() - start_time) * 1000

        log.info("research_complete", duration_ms=round(duration_ms, 2))

        return {
            "messages": [AIMessage(content=response.content)],
            "analysis": response.content,
            "iteration": state.get("iteration", 0) + 1,
            "error": None,
        }
    except Exception as exc:
        duration_ms = (time.monotonic() - start_time) * 1000
        log.error("research_failed", error=str(exc), duration_ms=round(duration_ms, 2))
        raise BedrockError(
            message=f"Research LLM call failed: {exc}",
            code="BEDROCK_RESEARCH_ERROR",
            detail={"topic": state.get("topic", "")[:100]},
        ) from exc
