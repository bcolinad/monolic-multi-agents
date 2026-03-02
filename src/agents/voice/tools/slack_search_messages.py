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
    logger.info(
        "slack_search_messages_placeholder",
        query=query[:100],
        channel=channel,
        reason="MCP not configured",
    )
    return "Slack MCP not configured — no results"
