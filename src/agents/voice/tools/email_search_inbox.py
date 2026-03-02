"""Tool: email_search_inbox — Search inbox via Email MCP.

Email inbox search requires IMAP configuration which is not yet supported.
This tool remains a stub until IMAP integration is implemented.
"""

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
        Status message indicating IMAP is not yet supported.
    """
    from src.config import get_settings

    settings = get_settings()

    if not settings.email_mcp_enabled:
        logger.info("email_search_not_enabled", query=query[:100])
        return "Email MCP not enabled — no results"

    if not settings.email_smtp_host:
        logger.warning("email_search_not_configured", query=query[:100])
        return "Email MCP not configured — missing SMTP host"

    logger.info("email_search_not_supported", query=query[:100])
    return "Email inbox search requires IMAP configuration (not yet supported)"
