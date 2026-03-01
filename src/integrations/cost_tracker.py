"""Cost tracking — record token usage per conversation in DynamoDB.

Uses atomic ``UpdateItem`` with ``ADD`` for safe concurrent increments.
"""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Any

import structlog
from botocore.exceptions import ClientError

from src.config import get_settings
from src.memory.checkpointer import get_dynamodb_client

logger = structlog.get_logger(__name__)


def _get_costs_table() -> Any:
    """Return the conversation_costs DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_conversation_costs_table)


def _get_summary_table() -> Any:
    """Return the usage_summary DynamoDB table."""
    settings = get_settings()
    client = get_dynamodb_client()
    return client.Table(settings.dynamodb_usage_summary_table)


def _calculate_cost(model_id: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate the dollar cost from token counts and pricing config.

    Args:
        model_id: The model ID used.
        input_tokens: Number of input tokens.
        output_tokens: Number of output tokens.

    Returns:
        Estimated cost in USD. Returns 0.0 if model not in pricing config.
    """
    settings = get_settings()
    pricing = settings.cost_pricing
    model_pricing = pricing.get(model_id)
    if not model_pricing:
        logger.warning(
            "cost_pricing_not_configured",
            model_id=model_id,
            hint="Add this model to COST_PRICING_CONFIG_RAW in .env",
        )
        return 0.0
    input_cost = (input_tokens / 1000) * model_pricing["input_per_1k"]
    output_cost = (output_tokens / 1000) * model_pricing["output_per_1k"]
    return round(input_cost + output_cost, 6)


def record_token_usage(
    session_id: str,
    user_id: str,
    model_id: str,
    input_tokens: int,
    output_tokens: int,
) -> None:
    """Record token usage for a conversation session.

    Uses DynamoDB atomic ``ADD`` to safely increment counters from
    concurrent requests within the same session.

    Args:
        session_id: The conversation session ID.
        user_id: The user who owns the session.
        model_id: The LLM model used.
        input_tokens: Number of input tokens consumed.
        output_tokens: Number of output tokens consumed.
    """
    cost = _calculate_cost(model_id, input_tokens, output_tokens)
    now = str(time.time())

    table = _get_costs_table()
    try:
        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression=(
                "ADD input_tokens :inp, output_tokens :out, total_cost :cost, invocation_count :one "
                "SET user_id = if_not_exists(user_id, :uid), "
                "model_id = :mid, "
                "updated_at = :ts, "
                "created_at = if_not_exists(created_at, :ts)"
            ),
            ExpressionAttributeValues={
                ":inp": input_tokens,
                ":out": output_tokens,
                ":cost": Decimal(str(cost)),
                ":one": 1,
                ":uid": user_id,
                ":mid": model_id,
                ":ts": now,
            },
        )
        logger.debug(
            "token_usage_recorded",
            session_id=session_id,
            model_id=model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
        )
    except ClientError as exc:
        logger.error("token_usage_record_failed", session_id=session_id, error=str(exc))


def update_session_latency(session_id: str, latency_ms: int) -> None:
    """Store the end-to-end research latency on the cost record.

    Called once after the graph execution completes.  If no cost record
    exists yet (e.g. the LLM was never invoked), this is a no-op because
    the ``update_item`` simply adds the attribute to a non-existent item
    which DynamoDB handles gracefully.

    Args:
        session_id: The conversation session ID.
        latency_ms: End-to-end execution time in milliseconds.
    """
    table = _get_costs_table()
    try:
        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression="SET latency_ms = :lat, updated_at = :ts",
            ExpressionAttributeValues={
                ":lat": latency_ms,
                ":ts": str(time.time()),
            },
        )
    except ClientError as exc:
        logger.error("session_latency_update_failed", session_id=session_id, error=str(exc))


def list_user_costs(
    user_id: str,
    *,
    limit: int = 50,
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict[str, Any]]:
    """List cost records for a user, newest first.

    Queries the ``user_id-created_at-index`` GSI on the
    ``conversation_costs`` table.

    Args:
        user_id: Owner to filter on.
        limit: Maximum items to return.
        start_time: Optional lower bound (Unix timestamp string).
        end_time: Optional upper bound (Unix timestamp string).

    Returns:
        List of cost record dicts sorted newest-first.
    """
    from boto3.dynamodb.conditions import Key

    table = _get_costs_table()

    key_condition: Any = Key("user_id").eq(user_id)
    if start_time and end_time:
        key_condition = key_condition & Key("created_at").between(start_time, end_time)
    elif start_time:
        key_condition = key_condition & Key("created_at").gte(start_time)
    elif end_time:
        key_condition = key_condition & Key("created_at").lte(end_time)

    try:
        response = table.query(
            IndexName="user_id-created_at-index",
            KeyConditionExpression=key_condition,
            ScanIndexForward=False,
            Limit=limit,
        )
        items: list[dict[str, Any]] = response.get("Items", [])
        return items
    except ClientError as exc:
        logger.error("list_user_costs_failed", user_id=user_id, error=str(exc))
        return []


def get_user_cost_summary(
    user_id: str,
    *,
    start_time: str | None = None,
    end_time: str | None = None,
) -> dict[str, Any]:
    """Aggregate cost data for a user across all sessions.

    Queries the ``user_id-created_at-index`` GSI and aggregates
    totals in Python: tokens, cost, invocations, and per-model breakdown.

    Args:
        user_id: Owner to aggregate for.
        start_time: Optional lower bound (Unix timestamp string).
        end_time: Optional upper bound (Unix timestamp string).

    Returns:
        Summary dict with totals and ``by_model`` breakdown list.
    """
    from boto3.dynamodb.conditions import Key

    table = _get_costs_table()

    key_condition: Any = Key("user_id").eq(user_id)
    if start_time and end_time:
        key_condition = key_condition & Key("created_at").between(start_time, end_time)
    elif start_time:
        key_condition = key_condition & Key("created_at").gte(start_time)
    elif end_time:
        key_condition = key_condition & Key("created_at").lte(end_time)

    items: list[dict[str, Any]] = []
    try:
        response = table.query(
            IndexName="user_id-created_at-index",
            KeyConditionExpression=key_condition,
        )
        items = response.get("Items", [])

        # Paginate through all results for accurate aggregation
        while "LastEvaluatedKey" in response:
            response = table.query(
                IndexName="user_id-created_at-index",
                KeyConditionExpression=key_condition,
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            items.extend(response.get("Items", []))
    except ClientError as exc:
        logger.error("get_user_cost_summary_failed", user_id=user_id, error=str(exc))

    total_input_tokens = 0
    total_output_tokens = 0
    total_cost = Decimal("0")
    total_invocations = 0
    by_model: dict[str, dict[str, Any]] = {}

    for item in items:
        inp = int(item.get("input_tokens", 0))
        out = int(item.get("output_tokens", 0))
        cost = Decimal(str(item.get("total_cost", 0)))
        invocations = int(item.get("invocation_count", 0))
        model_id = item.get("model_id", "unknown")

        total_input_tokens += inp
        total_output_tokens += out
        total_cost += cost
        total_invocations += invocations

        if model_id not in by_model:
            by_model[model_id] = {
                "model_id": model_id,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_cost": Decimal("0"),
                "invocation_count": 0,
                "session_count": 0,
            }
        by_model[model_id]["input_tokens"] += inp
        by_model[model_id]["output_tokens"] += out
        by_model[model_id]["total_cost"] += cost
        by_model[model_id]["invocation_count"] += invocations
        by_model[model_id]["session_count"] += 1

    # Convert Decimal to float for JSON serialization
    model_breakdowns = []
    for breakdown in by_model.values():
        breakdown["total_cost"] = float(breakdown["total_cost"])
        model_breakdowns.append(breakdown)

    return {
        "user_id": user_id,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_cost": float(total_cost),
        "total_invocations": total_invocations,
        "total_sessions": len(items),
        "by_model": model_breakdowns,
    }


def get_session_cost(session_id: str) -> dict[str, Any] | None:
    """Retrieve cost data for a conversation session.

    Args:
        session_id: The conversation session ID.

    Returns:
        Cost record dict or None if not found.
    """
    table = _get_costs_table()
    try:
        resp = table.get_item(Key={"session_id": session_id})
        item: dict[str, Any] | None = resp.get("Item")
        return item
    except ClientError as exc:
        logger.error("session_cost_query_failed", session_id=session_id, error=str(exc))
        return None
