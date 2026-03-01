"""Cost tracking — record token usage per conversation in DynamoDB.

Uses atomic ``UpdateItem`` with ``ADD`` for safe concurrent increments.
"""

from __future__ import annotations

import time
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
                ":cost": str(cost),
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
