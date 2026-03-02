"""DynamoDB repository for agent execution logs.

CRUD operations for the ``agent_execution_logs`` table.
"""

from __future__ import annotations

from typing import Any

import boto3
import structlog
from boto3.dynamodb.conditions import Key

from src.config import get_settings

logger = structlog.get_logger(__name__)

_table_resource: Any = None


def _get_table() -> Any:
    """Return the DynamoDB table resource (cached)."""
    global _table_resource
    if _table_resource is None:
        settings = get_settings()
        resource = boto3.resource(
            "dynamodb",
            region_name=settings.aws_region,
            endpoint_url=settings.aws_endpoint_url or None,
        )
        _table_resource = resource.Table(settings.dynamodb_agent_execution_logs_table)
    return _table_resource


def reset_table_resource() -> None:
    """Reset cached table resource (for testing)."""
    global _table_resource
    _table_resource = None


def save_agent_log(item: dict[str, Any]) -> None:
    """Write an agent execution log entry to DynamoDB.

    Args:
        item: Log entry dict with required keys (log_id, session_id, agent_name, etc.).
    """
    table = _get_table()
    table.put_item(Item=item)
    logger.debug("agent_log_saved", log_id=item.get("log_id"))


def list_logs_by_session(session_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
    """Query agent logs for a specific session.

    Args:
        session_id: Session identifier.
        limit: Maximum items to return.

    Returns:
        List of log entry dicts.
    """
    table = _get_table()
    response = table.query(
        IndexName="session_id-index",
        KeyConditionExpression=Key("session_id").eq(session_id),
        Limit=limit,
    )
    items: list[dict[str, Any]] = response.get("Items", [])
    return items


def list_logs_by_agent(
    agent_name: str,
    *,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Query agent logs by agent name, newest first.

    Args:
        agent_name: Agent name to filter on.
        limit: Maximum items to return.

    Returns:
        List of log entry dicts sorted by created_at descending.
    """
    table = _get_table()
    response = table.query(
        IndexName="agent_name-created_at-index",
        KeyConditionExpression=Key("agent_name").eq(agent_name),
        ScanIndexForward=False,
        Limit=limit,
    )
    items: list[dict[str, Any]] = response.get("Items", [])
    return items
