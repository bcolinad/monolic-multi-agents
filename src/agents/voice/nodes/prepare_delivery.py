"""Node: prepare_delivery — Format analysis result for Slack and Email delivery."""

from __future__ import annotations

import json
from typing import Any

import structlog

from src.agents.voice.prompts.format_message import FORMAT_MESSAGE_PROMPT
from src.agents.voice.state import VoiceState
from src.integrations.llm import invoke_llm_with_fallback
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("prepare_delivery")
async def prepare_delivery(state: VoiceState) -> dict[str, Any]:
    """Format the analysis result into Slack and Email messages.

    Uses a lightweight LLM (Haiku) to format the analysis result into
    delivery-ready messages for Slack and Email.

    Args:
        state: Current voice agent state with analysis_result.

    Returns:
        Updated state with slack_message, email_body, email_subject.
    """
    log = logger.bind(node="prepare_delivery", session_id=state.get("session_id", ""))
    log.info("prepare_delivery_started")

    analysis = state.get("analysis_result", {})

    if not analysis:
        log.warning("no_analysis_result")
        return {
            "slack_message": "No analysis result to deliver.",
            "email_body": "<p>No analysis result to deliver.</p>",
            "email_subject": "Research Analysis — No Results",
            "error": None,
        }

    try:
        from src.config import get_settings

        settings = get_settings()

        # Use LLM config from state; fall back to voice defaults from settings
        client_type = state.get("llm_client_type") or "bedrock"
        model_id = state.get("llm_client_model_id") or settings.voice_model_id
        fallback_model_id = state.get("llm_client_model_fallback_id")

        response = await invoke_llm_with_fallback(
            prompt=FORMAT_MESSAGE_PROMPT,
            invoke_kwargs={
                "query": state.get("query", ""),
                "topic": analysis.get("topic", ""),
                "summary": analysis.get("summary", ""),
                "key_findings": json.dumps(analysis.get("key_findings", [])),
                "confidence": str(analysis.get("confidence", 0.0)),
                "sources": json.dumps(analysis.get("sources", [])),
                "temporal_changes": json.dumps(analysis.get("temporal_changes", [])),
            },
            client_type=client_type,
            model_id=model_id,
            fallback_model_id=fallback_model_id,
            session_id=state.get("session_id", ""),
            user_id=state.get("user_id", ""),
        )

        content = response.content if isinstance(response.content, str) else str(response.content)

        # Parse LLM response
        try:
            parsed = json.loads(content)
            slack_message = parsed.get("slack_message", content)
            email_body = parsed.get("email_body", content)
            email_subject = parsed.get("email_subject", f"Research: {analysis.get('topic', 'Analysis')}")
        except json.JSONDecodeError:
            slack_message = content
            email_body = f"<pre>{content}</pre>"
            email_subject = f"Research: {analysis.get('topic', 'Analysis')}"

        log.info("prepare_delivery_complete")
        return {
            "slack_message": slack_message,
            "email_body": email_body,
            "email_subject": email_subject,
            "error": None,
        }

    except Exception as exc:
        log.error("prepare_delivery_failed", error=str(exc))
        # Fallback: use raw analysis data
        summary = analysis.get("summary", "Analysis complete")
        return {
            "slack_message": f"*Research Complete*\n{summary}",
            "email_body": f"<h1>Research Analysis</h1><p>{summary}</p>",
            "email_subject": f"Research: {analysis.get('topic', 'Analysis')}",
            "error": None,
        }
