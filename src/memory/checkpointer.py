"""DynamoDB checkpointer for LangGraph state persistence.

Uses LangGraph's native DynamoDB checkpointer for session state.
"""

from __future__ import annotations

import time
from decimal import Decimal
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


def _prepare_for_dynamodb(obj: Any) -> Any:
    """Recursively convert floats to Decimal for DynamoDB compatibility.

    DynamoDB rejects Python ``float`` values. This helper walks dicts and
    lists, converting every ``float`` to ``Decimal``.

    Args:
        obj: Arbitrary Python object (dict, list, scalar).

    Returns:
        The same structure with floats replaced by Decimals.
    """
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _prepare_for_dynamodb(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_prepare_for_dynamodb(item) for item in obj]
    return obj


async def save_session_metadata(
    session_id: str,
    user_id: str,
    query: str,
    status: str = "in_progress",
    llm_client_type: str | None = None,
    llm_client_model_id: str | None = None,
) -> None:
    """Save session metadata to DynamoDB.

    Args:
        session_id: Unique session identifier.
        user_id: User who initiated the session.
        query: Original research query.
        status: Session status.
        llm_client_type: LLM provider (e.g. ``"bedrock"``).
        llm_client_model_id: Model ID used for the session.
    """
    log = logger.bind(session_id=session_id, user_id=user_id)

    try:
        table = get_sessions_table()
        item: dict[str, Any] = {
            "session_id": session_id,
            "user_id": user_id,
            "query": query,
            "status": status,
            "created_at": str(time.time()),
            "updated_at": str(time.time()),
        }
        if llm_client_type is not None:
            item["llm_client_type"] = llm_client_type
        if llm_client_model_id is not None:
            item["llm_client_model_id"] = llm_client_model_id

        table.put_item(Item=item)
        log.info("session_metadata_saved", status=status)
    except Exception as exc:
        log.error("session_metadata_save_failed", error=str(exc))
        raise


async def update_session_status(
    session_id: str,
    status: str,
    *,
    latency_ms: int | None = None,
) -> None:
    """Update session status in DynamoDB.

    Args:
        session_id: Session to update.
        status: New status value.
        latency_ms: End-to-end research execution time in milliseconds.
    """
    log = logger.bind(session_id=session_id)

    try:
        table = get_sessions_table()
        update_expr = "SET #s = :status, updated_at = :ts"
        attr_names: dict[str, str] = {"#s": "status"}
        attr_values: dict[str, Any] = {
            ":status": status,
            ":ts": str(time.time()),
        }

        if latency_ms is not None:
            update_expr += ", latency_ms = :lat"
            attr_values[":lat"] = latency_ms

        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=attr_names,
            ExpressionAttributeValues=attr_values,
        )
        log.info("session_status_updated", status=status, latency_ms=latency_ms)
    except Exception as exc:
        log.error("session_status_update_failed", error=str(exc))
        raise


async def update_session_routing(
    session_id: str,
    intent: str,
    routed_agents: list[str],
    routing_decision: str,
) -> None:
    """Persist routing metadata onto the agent_sessions item.

    Args:
        session_id: Session to update.
        intent: Classified intent (e.g. ``"research_only"``).
        routed_agents: Ordered list of agents invoked.
        routing_decision: Human-readable routing explanation.
    """
    log = logger.bind(session_id=session_id)
    import json

    try:
        table = get_sessions_table()
        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression=(
                "SET intent = :intent, routed_agents = :ra, "
                "routing_decision = :rd, updated_at = :ts"
            ),
            ExpressionAttributeValues={
                ":intent": intent,
                ":ra": json.dumps(routed_agents),
                ":rd": routing_decision,
                ":ts": str(time.time()),
            },
        )
        log.info("session_routing_saved", intent=intent, routed_agents=routed_agents)
    except Exception as exc:
        log.error("session_routing_save_failed", error=str(exc))
        raise


async def save_session_result(session_id: str, result: dict[str, Any]) -> None:
    """Persist the research result dict onto the agent_sessions item.

    Args:
        session_id: Session to update.
        result: The ``AnalysisResult`` dict produced by the agent graph.
    """
    log = logger.bind(session_id=session_id)

    try:
        table = get_sessions_table()
        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression="SET #r = :result, updated_at = :ts",
            ExpressionAttributeNames={"#r": "result"},
            ExpressionAttributeValues={
                ":result": _prepare_for_dynamodb(result),
                ":ts": str(time.time()),
            },
        )
        log.info("session_result_saved")
    except Exception as exc:
        log.error("session_result_save_failed", error=str(exc))
        raise
