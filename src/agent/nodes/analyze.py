"""Node: analyze — Synthesize retrieved context into analysis using the LLM.

Takes all retrieved context (knowledge base docs, temporal facts, user context)
and produces a structured analysis via ChatBedrock.
"""

from __future__ import annotations

import json
import time
from typing import Any

import structlog
from langchain_core.messages import AIMessage

from src.agent.prompts import ANALYSIS_PROMPT
from src.agent.state import AgentState
from src.core.exceptions import BedrockError
from src.integrations.bedrock import get_llm
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


def _build_context_text(state: AgentState) -> str:
    """Assemble retrieved context into a single text block for the prompt."""
    parts: list[str] = []
    for doc in state.get("retrieved_context", []):
        parts.append(f"[Document] {doc.get('content', '')}")

    for fact in state.get("temporal_facts", []):
        parts.append(f"[Temporal Fact] {json.dumps(fact, default=str)}")

    user_ctx = state.get("user_context", {})
    if user_ctx.get("preferences"):
        parts.append(f"[User Preferences] {json.dumps(user_ctx['preferences'])}")

    return "\n\n".join(parts) if parts else "No additional context available."


@traced_node("analyze")
async def analyze(state: AgentState) -> dict[str, Any]:
    """Synthesize all context into a structured analysis.

    Args:
        state: Current agent state with retrieved_context, temporal_facts, user_context.

    Returns:
        Updated state with analysis result and needs_more_info flag.
    """
    log = logger.bind(
        node="analyze",
        session_id=state.get("session_id", ""),
        iteration=state.get("iteration", 0),
    )
    log.info("analysis_started")

    start_time = time.monotonic()

    context_text = _build_context_text(state)

    try:
        llm = get_llm()
        chain = ANALYSIS_PROMPT | llm
        response = await chain.ainvoke({"topic": state.get("topic", ""), "context": context_text})
        duration_ms = (time.monotonic() - start_time) * 1000

        content = response.content if isinstance(response.content, str) else str(response.content)
        try:
            analysis_data = json.loads(content)
            needs_more_info = analysis_data.get("needs_more_info", False)
        except json.JSONDecodeError:
            analysis_data = {"raw_response": content}
            needs_more_info = False

        log.info(
            "analysis_complete",
            duration_ms=round(duration_ms, 2),
            needs_more_info=needs_more_info,
        )

        return {
            "analysis": content,
            "messages": [AIMessage(content=content)],
            "needs_more_info": needs_more_info,
            "error": None,
        }
    except Exception as exc:
        duration_ms = (time.monotonic() - start_time) * 1000
        log.error("analysis_failed", error=str(exc), duration_ms=round(duration_ms, 2))
        raise BedrockError(
            message=f"Analysis LLM call failed: {exc}",
            code="BEDROCK_ANALYSIS_ERROR",
            detail={"topic": state.get("topic", "")[:100]},
        ) from exc
