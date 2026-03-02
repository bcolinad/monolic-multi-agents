"""Node: prepare_delivery — Format analysis result for Slack and Email delivery.

Uses deterministic formatters (no LLM call) for consistent, fast formatting.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.agents.voice.formatters import format_email, format_slack_blocks
from src.agents.voice.state import VoiceState
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("prepare_delivery")
async def prepare_delivery(state: VoiceState) -> dict[str, Any]:
    """Format the analysis result into Slack and Email messages.

    Uses deterministic formatters to produce Block Kit Slack messages
    and professional HTML emails from the analysis result.

    Args:
        state: Current voice agent state with analysis_result.

    Returns:
        Updated state with slack_message, slack_blocks, email_body, email_subject.
    """
    log = logger.bind(node="prepare_delivery", session_id=state.get("session_id", ""))
    log.info("prepare_delivery_started")

    analysis = state.get("analysis_result", {})

    if not analysis:
        log.warning("no_analysis_result")
        return {
            "slack_message": "No analysis result to deliver.",
            "slack_blocks": [],
            "email_body": "<p>No analysis result to deliver.</p>",
            "email_subject": "Research Analysis — No Results",
            "error": None,
        }

    try:
        slack_blocks, slack_fallback = format_slack_blocks(analysis)
        email_body, email_subject = format_email(analysis)

        log.info("prepare_delivery_complete")
        return {
            "slack_message": slack_fallback,
            "slack_blocks": slack_blocks,
            "email_body": email_body,
            "email_subject": email_subject,
            "error": None,
        }

    except Exception as exc:
        log.error("prepare_delivery_failed", error=str(exc))
        summary = analysis.get("summary", "Analysis complete")
        return {
            "slack_message": f"*Research Complete*\n{summary}",
            "slack_blocks": [],
            "email_body": f"<h1>Research Analysis</h1><p>{summary}</p>",
            "email_subject": f"Research: {analysis.get('topic', 'Analysis')}",
            "error": None,
        }
