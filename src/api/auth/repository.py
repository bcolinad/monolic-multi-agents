"""DynamoDB user repository for authentication."""

from __future__ import annotations

import time
from typing import Any

import structlog
from botocore.exceptions import ClientError

from src.config import get_settings
from src.memory.checkpointer import get_dynamodb_client

logger = structlog.get_logger(__name__)


def _get_users_table() -> Any:
    """Return the users DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_users_table)


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Fetch a user record by email via GSI.

    Args:
        email: The user's email address.

    Returns:
        User dict or None if not found.
    """
    table = _get_users_table()
    try:
        resp = table.query(
            IndexName="email-index",
            KeyConditionExpression="email = :e",
            ExpressionAttributeValues={":e": email},
            Limit=1,
        )
        items = resp.get("Items", [])
        return items[0] if items else None
    except ClientError as exc:
        logger.error("user_query_by_email_failed", email=email, error=str(exc))
        raise


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    """Fetch a user record by primary key.

    Args:
        user_id: The user's unique identifier.

    Returns:
        User dict or None if not found.
    """
    table = _get_users_table()
    try:
        resp = table.get_item(Key={"user_id": user_id})
        item: dict[str, Any] | None = resp.get("Item")
        return item
    except ClientError as exc:
        logger.error("user_query_by_id_failed", user_id=user_id, error=str(exc))
        raise


def create_user(user_id: str, email: str, hashed_password: str) -> dict[str, Any]:
    """Create a new user in DynamoDB.

    Args:
        user_id: Unique user identifier.
        email: User email.
        hashed_password: Bcrypt-hashed password.

    Returns:
        The created user item.
    """
    table = _get_users_table()
    now = str(time.time())
    item: dict[str, Any] = {
        "user_id": user_id,
        "email": email,
        "hashed_password": hashed_password,
        "created_at": now,
        "updated_at": now,
    }
    try:
        table.put_item(Item=item)
        logger.info("user_created", user_id=user_id, email=email)
        return item
    except ClientError as exc:
        logger.error("user_create_failed", user_id=user_id, error=str(exc))
        raise
