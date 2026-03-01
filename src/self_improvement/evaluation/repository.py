"""DynamoDB CRUD for evaluation records."""

from __future__ import annotations

from typing import Any

import structlog
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from src.config import get_settings
from src.memory.checkpointer import get_dynamodb_client

logger = structlog.get_logger(__name__)


def _get_table() -> Any:
    """Return the evaluation_records DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_evaluation_records_table)


def put_evaluation_record(record: dict[str, Any]) -> None:
    """Persist an evaluation record to DynamoDB."""
    table = _get_table()
    try:
        table.put_item(Item=record)
        logger.debug("evaluation_record_saved", evaluation_id=record.get("evaluation_id"))
    except ClientError as exc:
        logger.error("evaluation_record_save_failed", error=str(exc))
        raise


def get_evaluation_record(evaluation_id: str) -> dict[str, Any] | None:
    """Get a single evaluation record by ID."""
    table = _get_table()
    try:
        resp = table.get_item(Key={"evaluation_id": evaluation_id})
        item: dict[str, Any] | None = resp.get("Item")
        return item
    except ClientError as exc:
        logger.error("evaluation_record_get_failed", evaluation_id=evaluation_id, error=str(exc))
        return None


def get_evaluation_by_session(session_id: str) -> dict[str, Any] | None:
    """Get evaluation record by session ID via GSI."""
    table = _get_table()
    try:
        resp = table.query(
            IndexName="session_id-index",
            KeyConditionExpression=Key("session_id").eq(session_id),
            Limit=1,
        )
        items: list[dict[str, Any]] = resp.get("Items", [])
        return items[0] if items else None
    except ClientError as exc:
        logger.error("evaluation_session_query_failed", session_id=session_id, error=str(exc))
        return None


def list_evaluations(
    *,
    user_id: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List evaluation records with optional filters."""
    table = _get_table()
    try:
        if user_id:
            key_condition: Any = Key("user_id").eq(user_id)
            if start_time and end_time:
                key_condition = key_condition & Key("created_at").between(start_time, end_time)
            elif start_time:
                key_condition = key_condition & Key("created_at").gte(start_time)
            resp = table.query(
                IndexName="user_id-created_at-index",
                KeyConditionExpression=key_condition,
                Limit=limit,
                ScanIndexForward=False,
            )
        elif start_time:
            key_condition = Key("created_at").eq(start_time)
            resp = table.query(
                IndexName="created_at-index",
                KeyConditionExpression=key_condition,
                Limit=limit,
                ScanIndexForward=False,
            )
        else:
            resp = table.scan(Limit=limit)
        items: list[dict[str, Any]] = resp.get("Items", [])
        return items
    except ClientError as exc:
        logger.error("evaluation_list_failed", error=str(exc))
        return []


def list_evaluations_in_time_range(
    start_time: str,
    end_time: str,
    limit: int = 1000,
) -> list[dict[str, Any]]:
    """Scan evaluation records within a time range for analysis."""
    table = _get_table()
    try:
        resp = table.scan(
            FilterExpression="created_at BETWEEN :start AND :end_time",
            ExpressionAttributeValues={
                ":start": start_time,
                ":end_time": end_time,
            },
            Limit=limit,
        )
        items: list[dict[str, Any]] = resp.get("Items", [])
        return items
    except ClientError as exc:
        logger.error("evaluation_time_range_scan_failed", error=str(exc))
        return []
