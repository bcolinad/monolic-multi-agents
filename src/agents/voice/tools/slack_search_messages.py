"""Tool: slack_search_messages — Search for messages in Slack via MCP."""

from __future__ import annotations

import structlog
from langchain_core.tools import tool

from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@tool
@traced_tool("slack_search_messages")
async def slack_search_messages(query: str, channel: str = "") -> str:
    """Search for messages in Slack.

    Args:
        query: Search query string.
        channel: Optional channel to limit search scope.

    Returns:
        Search results or placeholder state.
    """
    from src.config import get_settings

    settings = get_settings()

    if not settings.slack_mcp_enabled:
        logger.info("slack_search_not_enabled", query=query[:100])
        return "Slack MCP not enabled — no results"

    if not settings.slack_bot_token:
        logger.warning("slack_search_not_configured", query=query[:100])
        return "Slack MCP not configured — missing bot token"

    logger.info(
        "slack_search_pending",
        query=query[:100],
        channel=channel,
    )
    return "Slack MCP integration pending — no results"
