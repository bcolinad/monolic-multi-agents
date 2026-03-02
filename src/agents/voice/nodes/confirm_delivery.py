"""Node: confirm_delivery — Aggregate delivery results."""

from __future__ import annotations

from typing import Any

import structlog

from src.agents.voice.state import VoiceState
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("confirm_delivery")
async def confirm_delivery(state: VoiceState) -> dict[str, Any]:
    """Aggregate delivery results from Slack and Email nodes.

    Args:
        state: Current voice agent state with delivery results.

    Returns:
        Updated state with final error status.
    """
    log = logger.bind(node="confirm_delivery", session_id=state.get("session_id", ""))

    slack_ok = state.get("slack_delivered", False)
    email_ok = state.get("email_delivered", False)

    log.info(
        "delivery_summary",
        slack_delivered=slack_ok,
        email_delivered=email_ok,
        slack_detail=state.get("slack_delivery_detail", ""),
        email_detail=state.get("email_delivery_detail", ""),
    )

    return {"error": None}
