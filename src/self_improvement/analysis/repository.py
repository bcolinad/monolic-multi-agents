"""DynamoDB CRUD for analysis reports."""

from __future__ import annotations

from typing import Any

import structlog
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from src.config import get_settings
from src.memory.checkpointer import get_dynamodb_client

logger = structlog.get_logger(__name__)


def _get_table() -> Any:
    """Return the analysis_reports DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_analysis_reports_table)


def put_analysis_report(report: dict[str, Any]) -> None:
    """Persist an analysis report to DynamoDB."""
    table = _get_table()
    try:
        table.put_item(Item=report)
        logger.debug("analysis_report_saved", report_id=report.get("report_id"))
    except ClientError as exc:
        logger.error("analysis_report_save_failed", error=str(exc))
        raise


def get_analysis_report(report_id: str) -> dict[str, Any] | None:
    """Get a single analysis report by ID."""
    table = _get_table()
    try:
        resp = table.get_item(Key={"report_id": report_id})
        item: dict[str, Any] | None = resp.get("Item")
        return item
    except ClientError as exc:
        logger.error("analysis_report_get_failed", report_id=report_id, error=str(exc))
        return None


def list_analysis_reports(
    *,
    prompt_name: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List analysis reports with optional prompt_name filter."""
    table = _get_table()
    try:
        if prompt_name:
            resp = table.query(
                IndexName="prompt_name-created_at-index",
                KeyConditionExpression=Key("prompt_name").eq(prompt_name),
                Limit=limit,
                ScanIndexForward=False,
            )
        else:
            resp = table.scan(Limit=limit)
        items: list[dict[str, Any]] = resp.get("Items", [])
        return items
    except ClientError as exc:
        logger.error("analysis_reports_list_failed", error=str(exc))
        return []
