"""High-level agent execution logging service.

Writes structured audit trail entries to DynamoDB for each agent invocation.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import structlog
from ulid import ULID

from src.services.agent_logger_repository import save_agent_log

logger = structlog.get_logger(__name__)


async def log_agent_execution(
    *,
    session_id: str,
    agent_name: str,
    user_id: str,
    input_summary: str,
    output_summary: str,
    duration_ms: int,
    estimated_cost: float = 0.0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    langsmith_trace_id: str | None = None,
    status: str = "success",
    error_detail: str | None = None,
) -> dict[str, Any]:
    """Log an agent execution to DynamoDB.

    Args:
        session_id: Session identifier.
        agent_name: Name of the agent (e.g. "brain", "voice").
        user_id: User identifier.
        input_summary: Truncated input for audit.
        output_summary: Truncated output for audit.
        duration_ms: Execution duration in milliseconds.
        estimated_cost: Estimated cost in USD.
        input_tokens: Input token count.
        output_tokens: Output token count.
        langsmith_trace_id: Optional LangSmith trace ID.
        status: "success" or "failed".
        error_detail: Error message if status is "failed".

    Returns:
        The log entry dict that was written.
    """
    log_id = str(ULID())
    created_at = datetime.now(tz=UTC).isoformat()

    item: dict[str, Any] = {
        "log_id": log_id,
        "session_id": session_id,
        "agent_name": agent_name,
        "user_id": user_id,
        "created_at": created_at,
        "input_summary": input_summary[:500],
        "output_summary": output_summary[:500],
        "duration_ms": duration_ms,
        "estimated_cost": str(estimated_cost),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "status": status,
    }

    if langsmith_trace_id:
        item["langsmith_trace_id"] = langsmith_trace_id
    if error_detail:
        item["error_detail"] = error_detail

    try:
        save_agent_log(item)
    except Exception as exc:
        logger.warning(
            "agent_log_save_failed",
            log_id=log_id,
            agent_name=agent_name,
            error=str(exc),
        )

    return item
