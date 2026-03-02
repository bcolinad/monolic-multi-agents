"""Tool: email_search_inbox — Search inbox via Email MCP."""

from __future__ import annotations

import structlog
from langchain_core.tools import tool

from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@tool
@traced_tool("email_search_inbox")
async def email_search_inbox(query: str) -> str:
    """Search the email inbox.

    Args:
        query: Search query string.

    Returns:
        Search results or placeholder state.
    """
    logger.info(
        "email_search_inbox_placeholder",
        query=query[:100],
        reason="MCP not configured",
    )
    return "Email MCP not configured — no results"
