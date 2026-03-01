"""Node: deliver — Send results via Email MCP and Slack MCP.

MCP errors fail open: log the failure but do not block agent output.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.agent.state import AgentState
from src.core.exceptions import MCPError
from src.observability.spans import traced_node

logger = structlog.get_logger(__name__)


@traced_node("deliver")
async def deliver(state: AgentState) -> dict[str, Any]:
    """Deliver analysis results via configured MCP integrations.

    Attempts to send results via Email MCP and Slack MCP.
    Failures are logged but do not block — the result is always returned.

    Args:
        state: Current agent state with result dict.

    Returns:
        State with delivery status (result is unchanged).
    """
    log = logger.bind(node="deliver", session_id=state.get("session_id", ""))
    log.info("deliver_started")

    result = state.get("result", {})

    if not result:
        log.warning("no_result_to_deliver")
        return {"error": None}

    # Email MCP delivery (fail open)
    try:
        await _deliver_email(result, log)
    except MCPError as exc:
        log.error("email_delivery_failed", error=str(exc))
    except Exception as exc:
        log.error("email_delivery_unexpected_error", error=str(exc))

    # Slack MCP delivery (fail open)
    try:
        await _deliver_slack(result, log)
    except MCPError as exc:
        log.error("slack_delivery_failed", error=str(exc))
    except Exception as exc:
        log.error("slack_delivery_unexpected_error", error=str(exc))

    log.info("deliver_complete")
    return {"error": None}


async def _deliver_email(result: dict[str, Any], log: Any) -> None:
    """Send analysis result via Email MCP.

    This is a placeholder for the Email MCP integration.
    In production, this would call the Email MCP server.
    """
    log.info("email_delivery_skipped", reason="MCP not configured")


async def _deliver_slack(result: dict[str, Any], log: Any) -> None:
    """Post analysis result to Slack via Slack MCP.

    This is a placeholder for the Slack MCP integration.
    In production, this would call the Slack MCP server.
    """
    log.info("slack_delivery_skipped", reason="MCP not configured")
