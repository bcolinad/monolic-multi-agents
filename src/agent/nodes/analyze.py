"""Node: analyze — Synthesize retrieved context into analysis using the LLM.

Takes all retrieved context (knowledge base docs, temporal facts, user context)
and produces a structured analysis via the configured LLM provider.
Supports map-reduce for large document sets.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import structlog
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage

from src.agent.prompts import ANALYSIS_PROMPT, MAP_PROMPT
from src.agent.state import AgentState
from src.agent.utils import strip_markdown_fences
from src.core.exceptions import LLMProviderError
from src.integrations.llm import get_llm_for_provider
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)

MAP_REDUCE_THRESHOLD = 5


def _build_context_text(
    state: AgentState,
    *,
    chunk_summaries: list[dict[str, Any]] | None = None,
) -> str:
    """Assemble retrieved context into a single text block for the prompt.

    Args:
        state: Current agent state.
        chunk_summaries: If provided, use these map-phase summaries instead
            of raw retrieved_context documents.
    """
    parts: list[str] = []

    if chunk_summaries is not None:
        for i, summary in enumerate(chunk_summaries, 1):
            parts.append(f"[Chunk {i} Summary] {summary.get('chunk_summary', '')}")
            for fact in summary.get("key_facts", []):
                parts.append(f"  - Fact: {fact}")
    else:
        for doc in state.get("retrieved_context", []):
            parts.append(f"[Document] {doc.get('content', '')}")

    for fact in state.get("temporal_facts", []):
        parts.append(f"[Temporal Fact] {json.dumps(fact, default=str)}")

    user_ctx = state.get("user_context", {})
    if user_ctx.get("preferences"):
        parts.append(f"[User Preferences] {json.dumps(user_ctx['preferences'])}")

    return "\n\n".join(parts) if parts else "No additional context available."


async def _map_chunk(llm: BaseChatModel, topic: str, chunk_content: str) -> dict[str, Any]:
    """Map phase: summarize a single document chunk with respect to the topic."""
    chain = MAP_PROMPT | llm
    response = await chain.ainvoke({"topic": topic, "chunk": chunk_content})
    raw = response.content if isinstance(response.content, str) else str(response.content)
    cleaned = strip_markdown_fences(raw)
    try:
        return json.loads(cleaned)  # type: ignore[no-any-return]
    except json.JSONDecodeError:
        return {"chunk_summary": cleaned, "key_facts": [], "entities_mentioned": [], "temporal_data": []}


@traced_node("analyze")
async def analyze(state: AgentState) -> dict[str, Any]:
    """Synthesize all context into a structured analysis.

    Uses map-reduce when the number of retrieved documents exceeds
    MAP_REDUCE_THRESHOLD to avoid token limit issues.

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

    client_type = state.get("llm_client_type", "bedrock")
    model_id = state.get("llm_client_model_id", "")
    topic = state.get("topic", "")
    docs = state.get("retrieved_context", [])

    try:
        llm = get_llm_for_provider(client_type, model_id)

        # Map-reduce for large document sets
        chunk_summaries: list[dict[str, Any]] | None = None
        if len(docs) > MAP_REDUCE_THRESHOLD:
            log.info("map_reduce_started", doc_count=len(docs))
            map_tasks = [_map_chunk(llm, topic, doc.get("content", "")) for doc in docs]
            chunk_summaries = await asyncio.gather(*map_tasks)
            log.info("map_phase_complete", chunk_count=len(chunk_summaries))

        context_text = _build_context_text(state, chunk_summaries=chunk_summaries)

        chain = ANALYSIS_PROMPT | llm
        response = await chain.ainvoke({"topic": topic, "context": context_text})
        duration_ms = (time.monotonic() - start_time) * 1000

        raw_content = response.content if isinstance(response.content, str) else str(response.content)
        cleaned_content = strip_markdown_fences(raw_content)

        try:
            analysis_data = json.loads(cleaned_content)
            needs_more_info = analysis_data.get("needs_more_info", False)
        except json.JSONDecodeError:
            analysis_data = {"raw_response": cleaned_content}
            needs_more_info = False

        # Build feedback for the research node when looping back
        analysis_feedback = ""
        if needs_more_info:
            reasoning = analysis_data.get("reasoning", "")
            gaps = analysis_data.get("information_gaps", [])
            feedback_parts: list[str] = []
            if reasoning:
                feedback_parts.append(f"Reasoning: {reasoning}")
            if gaps:
                feedback_parts.append("Information gaps:\n- " + "\n- ".join(gaps))
            analysis_feedback = "\n".join(feedback_parts)

        log.info(
            "analysis_complete",
            duration_ms=round(duration_ms, 2),
            needs_more_info=needs_more_info,
        )

        return {
            "analysis": cleaned_content,
            "messages": [AIMessage(content=cleaned_content)],
            "needs_more_info": needs_more_info,
            "analysis_feedback": analysis_feedback,
            "error": None,
        }
    except LLMProviderError:
        raise
    except Exception as exc:
        duration_ms = (time.monotonic() - start_time) * 1000
        log.error("analysis_failed", error=str(exc), duration_ms=round(duration_ms, 2))
        raise LLMProviderError(
            message=f"Analysis LLM call failed: {exc}",
            code="LLM_ANALYSIS_ERROR",
            detail={"topic": state.get("topic", "")[:100], "provider": client_type},
        ) from exc
