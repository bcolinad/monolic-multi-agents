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
    logger.info(
        "slack_send_message_placeholder",
        channel=channel,
        message_length=len(message),
        reason="MCP not configured",
    )
    return "Slack MCP not configured — message not sent"
