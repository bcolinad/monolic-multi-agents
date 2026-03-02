"""Tool: slack_send_message — Send a message to a Slack channel via slack_sdk."""

from __future__ import annotations

from typing import Any

import structlog
from langchain_core.tools import tool

from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@tool
@traced_tool("slack_send_message")
async def slack_send_message(
    channel: str,
    message: str,
    blocks: list[dict[str, Any]] | None = None,
) -> str:
    """Send a message to a Slack channel.

    Args:
        channel: Slack channel name or ID.
        message: Message content (plain-text fallback).
        blocks: Optional Slack Block Kit blocks for rich formatting.

    Returns:
        Status string indicating success or failure.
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
        "slack_send_message_sending",
        channel=channel,
        message_length=len(message),
        has_blocks=blocks is not None,
    )

    try:
        from slack_sdk.web.async_client import AsyncWebClient

        client = AsyncWebClient(token=settings.slack_bot_token)
        post_kwargs: dict[str, Any] = {"channel": channel, "text": message}
        if blocks:
            post_kwargs["blocks"] = blocks
        response = await client.chat_postMessage(**post_kwargs)

        if response.get("ok"):
            ts = response.get("ts", "")
            logger.info("slack_send_message_success", channel=channel, ts=ts)
            return f"Message sent to {channel} (ts={ts})"

        error = response.get("error", "unknown error")
        logger.error("slack_send_message_api_error", channel=channel, error=error)
        return f"Slack API error: {error}"
    except Exception as exc:
        logger.error("slack_send_message_failed", channel=channel, error=str(exc))
        return f"Slack delivery failed: {exc}"
