"""DynamoDB CRUD for prompt proposals."""

from __future__ import annotations

from typing import Any

import structlog
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from src.config import get_settings
from src.memory.checkpointer import get_dynamodb_client

logger = structlog.get_logger(__name__)


def _get_table() -> Any:
    """Return the prompt_proposals DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_prompt_proposals_table)


def put_proposal(proposal: dict[str, Any]) -> None:
    """Persist a prompt proposal to DynamoDB."""
    table = _get_table()
    try:
        table.put_item(Item=proposal)
        logger.debug("proposal_saved", proposal_id=proposal.get("proposal_id"))
    except ClientError as exc:
        logger.error("proposal_save_failed", error=str(exc))
        raise


def get_proposal(proposal_id: str) -> dict[str, Any] | None:
    """Get a single prompt proposal by ID."""
    table = _get_table()
    try:
        resp = table.get_item(Key={"proposal_id": proposal_id})
        item: dict[str, Any] | None = resp.get("Item")
        return item
    except ClientError as exc:
        logger.error("proposal_get_failed", proposal_id=proposal_id, error=str(exc))
        return None


def update_proposal(proposal_id: str, updates: dict[str, Any]) -> None:
    """Update fields on an existing proposal."""
    table = _get_table()
    expr_parts: list[str] = []
    attr_values: dict[str, Any] = {}
    attr_names: dict[str, str] = {}

    for key, value in updates.items():
        safe_key = f"#{key}"
        val_key = f":{key}"
        expr_parts.append(f"{safe_key} = {val_key}")
        attr_values[val_key] = value
        attr_names[safe_key] = key

    if not expr_parts:
        return

    try:
        table.update_item(
            Key={"proposal_id": proposal_id},
            UpdateExpression="SET " + ", ".join(expr_parts),
            ExpressionAttributeValues=attr_values,
            ExpressionAttributeNames=attr_names,
        )
        logger.debug("proposal_updated", proposal_id=proposal_id, fields=list(updates.keys()))
    except ClientError as exc:
        logger.error("proposal_update_failed", proposal_id=proposal_id, error=str(exc))
        raise


def list_proposals(
    *,
    prompt_name: str | None = None,
    review_status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List proposals with optional filters."""
    table = _get_table()
    try:
        if prompt_name:
            resp = table.query(
                IndexName="prompt_name-created_at-index",
                KeyConditionExpression=Key("prompt_name").eq(prompt_name),
                Limit=limit,
                ScanIndexForward=False,
            )
        elif review_status:
            resp = table.query(
                IndexName="review_status-created_at-index",
                KeyConditionExpression=Key("review_status").eq(review_status),
                Limit=limit,
                ScanIndexForward=False,
            )
        else:
            resp = table.scan(Limit=limit)
        items: list[dict[str, Any]] = resp.get("Items", [])
        return items
    except ClientError as exc:
        logger.error("proposals_list_failed", error=str(exc))
        return []
