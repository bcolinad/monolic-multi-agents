"""Node: format_output — Convert raw analysis into typed AnalysisResult.

Parses the LLM analysis JSON and constructs a validated Pydantic model.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import structlog

from src.agents.brain.state import AgentState
from src.agents.brain.utils import strip_markdown_fences
from src.core.types import AnalysisResult, Source, TemporalChange
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("format_output")
async def format_output(state: AgentState) -> dict[str, Any]:
    """Format raw analysis into a typed AnalysisResult.

    Parses the analysis JSON from the LLM and validates it into the
    AnalysisResult Pydantic model.

    Args:
        state: Current agent state with analysis string.

    Returns:
        Updated state with validated result dict.
    """
    log = logger.bind(node="format_output", session_id=state.get("session_id", ""))
    log.info("format_output_started")

    analysis_raw = state.get("analysis", "")

    try:
        cleaned = strip_markdown_fences(analysis_raw) if isinstance(analysis_raw, str) else ""
        if not cleaned:
            raise ValueError("empty analysis")
        analysis_data = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError, ValueError):
        log.warning("analysis_not_json, using raw text")
        analysis_data = {
            "summary": analysis_raw[:500] if analysis_raw else "No analysis available",
            "key_findings": [],
            "temporal_changes": [],
            "confidence": 0.5,
            "sources": [],
        }

    # Build temporal changes
    temporal_changes = []
    for tc in analysis_data.get("temporal_changes", []):
        try:
            valid_from = tc.get("valid_from", "")
            if isinstance(valid_from, str):
                valid_from = datetime.fromisoformat(valid_from.replace("Z", "+00:00"))
            temporal_changes.append(
                TemporalChange(
                    entity=tc.get("entity", ""),
                    attribute=tc.get("attribute", ""),
                    old_value=tc.get("old_value"),
                    new_value=tc.get("new_value", ""),
                    valid_from=valid_from,
                    valid_to=None,
                    source=tc.get("source", ""),
                )
            )
        except Exception as exc:
            log.warning("temporal_change_parse_failed", error=str(exc))

    # Build sources
    sources = []
    for src_data in analysis_data.get("sources", []):
        try:
            sources.append(
                Source(
                    title=src_data.get("title", ""),
                    url=src_data.get("url"),
                    snippet=src_data.get("snippet", ""),
                    relevance_score=float(src_data.get("relevance_score", 0.0)),
                )
            )
        except Exception as exc:
            log.warning("source_parse_failed", error=str(exc))

    result = AnalysisResult(
        summary=analysis_data.get("summary", ""),
        key_findings=analysis_data.get("key_findings", []),
        temporal_changes=temporal_changes,
        confidence=float(analysis_data.get("confidence", 0.5)),
        sources=sources,
        topic=state.get("topic", ""),
        generated_at=datetime.utcnow(),
    )

    log.info("format_output_complete", confidence=result.confidence)

    return {
        "result": result.model_dump(mode="json"),
        "error": None,
    }
