"""Tool: email_send — Send an email via Email MCP."""

from __future__ import annotations

import structlog
from langchain_core.tools import tool

from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@tool
@traced_tool("email_send")
async def email_send(to: str, subject: str, body: str) -> str:
    """Send an email.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Email body (HTML supported).

    Returns:
        Status string indicating success or placeholder state.
    """
    logger.info(
        "email_send_placeholder",
        to=to,
        subject=subject[:100],
        body_length=len(body),
        reason="MCP not configured",
    )
    return "Email MCP not configured — email not sent"
