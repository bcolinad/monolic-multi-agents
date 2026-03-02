"""Tool: slack_search_messages — Search for messages in Slack via slack_sdk."""

from __future__ import annotations

import json
from typing import Any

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
        Search results or status string.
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
        "slack_search_sending",
        query=query[:100],
        channel=channel,
    )

    try:
        from slack_sdk.web.async_client import AsyncWebClient

        client = AsyncWebClient(token=settings.slack_bot_token)

        search_query = f"in:{channel} {query}" if channel else query
        response = await client.search_messages(query=search_query, count=10)

        if not response.get("ok"):
            error = response.get("error", "unknown error")
            logger.error("slack_search_api_error", error=error)
            return f"Slack search error: {error}"

        messages_data: dict[str, Any] = response.get("messages", {})
        matches: list[dict[str, Any]] = messages_data.get("matches", [])
        results = [
            {
                "text": str(msg.get("text", ""))[:200],
                "channel": str(msg.get("channel", {}).get("name", "")),
                "user": str(msg.get("username", "")),
                "ts": str(msg.get("ts", "")),
            }
            for msg in matches[:10]
        ]

        logger.info("slack_search_success", result_count=len(results))
        return json.dumps(results) if results else "No messages found"
    except Exception as exc:
        logger.error("slack_search_failed", error=str(exc))
        return f"Slack search failed: {exc}"
