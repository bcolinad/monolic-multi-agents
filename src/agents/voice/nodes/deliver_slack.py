"""Node: deliver_slack — Send formatted message to Slack via slack_sdk.

Fail-open: errors are logged but do not block the pipeline.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.agents.voice.state import VoiceState
from src.agents.voice.tools.slack_send_message import slack_send_message
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)

_FAILURE_PHRASES = ("not enabled", "not configured", "delivery failed", "api error")


@traced_node("deliver_slack")
async def deliver_slack(state: VoiceState) -> dict[str, Any]:
    """Deliver analysis via Slack.

    Attempts to send the formatted Slack message. Fails open — errors
    are recorded in state but do not stop the pipeline.

    Args:
        state: Current voice agent state with slack_message and slack_blocks.

    Returns:
        Updated state with slack_delivered and slack_delivery_detail.
    """
    log = logger.bind(node="deliver_slack", session_id=state.get("session_id", ""))
    log.info("deliver_slack_started")

    # Skip if Slack delivery was not requested by the user
    if not state.get("send_slack", True):
        log.info("deliver_slack_skipped", reason="not requested")
        return {
            "slack_delivered": False,
            "slack_delivery_detail": "Slack delivery not requested",
        }

    message = state.get("slack_message", "")
    if not message:
        return {
            "slack_delivered": False,
            "slack_delivery_detail": "No message to deliver",
        }

    try:
        from src.config import get_settings

        settings = get_settings()
        channel = state.get("slack_channel") or settings.slack_default_channel or "research-updates"
        blocks: list[dict[str, Any]] = state.get("slack_blocks", [])

        invoke_kwargs: dict[str, Any] = {"channel": channel, "message": message}
        if blocks:
            invoke_kwargs["blocks"] = blocks

        result = await slack_send_message.ainvoke(invoke_kwargs)
        result_lower = str(result).lower()
        delivered = not any(phrase in result_lower for phrase in _FAILURE_PHRASES)

        log.info("deliver_slack_complete", delivered=delivered)
        return {
            "slack_delivered": delivered,
            "slack_delivery_detail": str(result),
        }
    except Exception as exc:
        log.error("deliver_slack_failed", error=str(exc))
        return {
            "slack_delivered": False,
            "slack_delivery_detail": f"Delivery failed: {exc}",
        }
