"""Tool: slack_send_message — Send a message to a Slack channel via MCP."""

from __future__ import annotations

import structlog
from langchain_core.tools import tool

from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@tool
@traced_tool("slack_send_message")
async def slack_send_message(channel: str, message: str) -> str:
    """Send a message to a Slack channel.

    Args:
        channel: Slack channel name or ID.
        message: Message content (markdown supported).

    Returns:
        Status string indicating success or placeholder state.
    """
    from src.config import get_settings

    settings = get_settings()

    if not settings.slack_mcp_enabled:
        logger.info("slack_send_message_not_enabled", channel=channel)
        return "Slack MCP not enabled — message not sent"

    if not settings.slack_bot_token:
        logger.warning("slack_send_message_not_configured", channel=channel)
        return "Slack MCP not configured — missing bot token"

    logger.info(
        "slack_send_message_pending",
        channel=channel,
        message_length=len(message),
    )
    return "Slack MCP integration pending — message not sent"
