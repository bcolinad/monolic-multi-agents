"""Node: deliver_email — Send formatted email via aiosmtplib.

Fail-open: errors are logged but do not block the pipeline.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.agents.voice.state import VoiceState
from src.agents.voice.tools.email_send import email_send
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)

_FAILURE_PHRASES = ("not enabled", "not configured", "delivery failed")


@traced_node("deliver_email")
async def deliver_email(state: VoiceState) -> dict[str, Any]:
    """Deliver analysis via Email.

    Attempts to send the formatted email. Fails open — errors
    are recorded in state but do not stop the pipeline.

    Args:
        state: Current voice agent state with email_body and email_subject.

    Returns:
        Updated state with email_delivered and email_delivery_detail.
    """
    log = logger.bind(node="deliver_email", session_id=state.get("session_id", ""))
    log.info("deliver_email_started")

    # Skip if Email delivery was not requested by the user
    if not state.get("send_email", True):
        log.info("deliver_email_skipped", reason="not requested")
        return {
            "email_delivered": False,
            "email_delivery_detail": "Email delivery not requested",
        }

    body = state.get("email_body", "")
    subject = state.get("email_subject", "")

    if not body:
        return {
            "email_delivered": False,
            "email_delivery_detail": "No email body to deliver",
        }

    try:
        from src.config import get_settings

        settings = get_settings()
        recipient = state.get("user_email") or settings.email_from_address or ""

        result = await email_send.ainvoke({"to": recipient, "subject": subject, "body": body})
        result_lower = str(result).lower()
        delivered = not any(phrase in result_lower for phrase in _FAILURE_PHRASES)

        log.info("deliver_email_complete", delivered=delivered)
        return {
            "email_delivered": delivered,
            "email_delivery_detail": str(result),
        }
    except Exception as exc:
        log.error("deliver_email_failed", error=str(exc))
        return {
            "email_delivered": False,
            "email_delivery_detail": f"Delivery failed: {exc}",
        }
