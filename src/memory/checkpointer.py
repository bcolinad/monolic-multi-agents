"""DynamoDB checkpointer for LangGraph state persistence.

Uses LangGraph's native DynamoDB checkpointer for session state.
"""

from __future__ import annotations

import time
from functools import lru_cache
from typing import Any

import boto3
import structlog

from src.config import get_settings

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def get_dynamodb_client() -> Any:
    """Return a cached DynamoDB resource client.

    Returns:
        boto3 DynamoDB resource configured from settings.
    """
    settings = get_settings()

    kwargs: dict[str, Any] = {
        "region_name": settings.aws_region,
    }

    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url

    resource = boto3.resource("dynamodb", **kwargs)
    logger.info("dynamodb_client_initialized", region=settings.aws_region)
    return resource


def get_sessions_table() -> Any:
    """Return the agent_sessions DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_sessions_table)


async def save_session_metadata(
    session_id: str,
    user_id: str,
    query: str,
    status: str = "in_progress",
) -> None:
    """Save session metadata to DynamoDB.

    Args:
        session_id: Unique session identifier.
        user_id: User who initiated the session.
        query: Original research query.
        status: Session status.
    """
    log = logger.bind(session_id=session_id, user_id=user_id)

    try:
        table = get_sessions_table()
        table.put_item(
            Item={
                "session_id": session_id,
                "user_id": user_id,
                "query": query,
                "status": status,
                "created_at": str(time.time()),
                "updated_at": str(time.time()),
            }
        )
        log.info("session_metadata_saved", status=status)
    except Exception as exc:
        log.error("session_metadata_save_failed", error=str(exc))
        raise


async def update_session_status(session_id: str, status: str) -> None:
    """Update session status in DynamoDB.

    Args:
        session_id: Session to update.
        status: New status value.
    """
    log = logger.bind(session_id=session_id)

    try:
        table = get_sessions_table()
        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression="SET #s = :status, updated_at = :ts",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":status": status,
                ":ts": str(time.time()),
            },
        )
        log.info("session_status_updated", status=status)
    except Exception as exc:
        log.error("session_status_update_failed", error=str(exc))
        raise
