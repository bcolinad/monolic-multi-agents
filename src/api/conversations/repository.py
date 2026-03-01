"""DynamoDB repository for conversation (session) history.

Queries the ``agent_sessions`` table and its ``user_id-index`` GSI
to list, retrieve, and soft-delete conversations.
"""

from __future__ import annotations

import time
from typing import Any

import structlog
from boto3.dynamodb.conditions import Key

from src.memory.checkpointer import get_sessions_table

logger = structlog.get_logger(__name__)


def list_user_conversations(
    user_id: str,
    *,
    limit: int = 50,
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict[str, Any]]:
    """List conversations for a user, newest first.

    Queries the ``user_id-index`` GSI.  Excludes soft-deleted sessions.

    Args:
        user_id: Owner to filter on.
        limit: Maximum items to return.
        start_time: Optional lower bound (Unix timestamp string).
        end_time: Optional upper bound (Unix timestamp string).

    Returns:
        List of session dicts sorted newest-first.
    """
    table = get_sessions_table()

    key_condition: Any = Key("user_id").eq(user_id)
    if start_time and end_time:
        key_condition = key_condition & Key("created_at").between(start_time, end_time)
    elif start_time:
        key_condition = key_condition & Key("created_at").gte(start_time)
    elif end_time:
        key_condition = key_condition & Key("created_at").lte(end_time)

    response = table.query(
        IndexName="user_id-index",
        KeyConditionExpression=key_condition,
        ScanIndexForward=False,
        Limit=limit,
    )
    items: list[dict[str, Any]] = response.get("Items", [])
    return [item for item in items if item.get("status") != "deleted"]


def get_conversation(session_id: str) -> dict[str, Any] | None:
    """Retrieve a single conversation by session ID.

    Args:
        session_id: Primary key of the session.

    Returns:
        Session dict or None if not found.
    """
    table = get_sessions_table()
    response = table.get_item(Key={"session_id": session_id})
    item: dict[str, Any] | None = response.get("Item")
    if item and item.get("status") == "deleted":
        return None
    return item


def delete_conversation(session_id: str) -> bool:
    """Soft-delete a conversation by setting status to 'deleted'.

    Args:
        session_id: Primary key of the session.

    Returns:
        True if the item was updated, False if not found.
    """
    table = get_sessions_table()
    response = table.get_item(Key={"session_id": session_id})
    if not response.get("Item"):
        return False

    table.update_item(
        Key={"session_id": session_id},
        UpdateExpression="SET #s = :status, updated_at = :ts",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={
            ":status": "deleted",
            ":ts": str(time.time()),
        },
    )
    logger.info("conversation_soft_deleted", session_id=session_id)
    return True
