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
    from src.config import get_settings

    settings = get_settings()

    if not settings.email_mcp_enabled:
        logger.info("email_send_not_enabled", to=to)
        return "Email MCP not enabled — email not sent"

    if not settings.email_smtp_host:
        logger.warning("email_send_not_configured", to=to)
        return "Email MCP not configured — missing SMTP host"

    logger.info(
        "email_send_pending",
        to=to,
        subject=subject[:100],
        body_length=len(body),
    )
    return "Email MCP integration pending — email not sent"
