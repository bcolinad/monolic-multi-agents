"""Application metrics — tool latency, confidence tracking, error rates.

Uses structlog for structured metric events. In production, these are
ingested by CloudWatch via JSON structured logs.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import structlog

logger = structlog.get_logger("metrics")


@asynccontextmanager
async def track_tool_latency(tool_name: str, **extra: Any) -> AsyncIterator[None]:
    """Context manager to track tool execution latency.

    Emits a structured log event with duration_ms on completion.

    Args:
        tool_name: Name of the tool being tracked.
        **extra: Additional fields to include in the log event.
    """
    start = time.monotonic()
    try:
        yield
    finally:
        duration_ms = (time.monotonic() - start) * 1000
        logger.info(
            "tool_latency",
            tool=tool_name,
            duration_ms=round(duration_ms, 2),
            **extra,
        )


def track_confidence(session_id: str, topic: str, confidence: float) -> None:
    """Track analysis confidence score for monitoring over time.

    Args:
        session_id: Session identifier.
        topic: Research topic.
        confidence: Confidence score (0.0 to 1.0).
    """
    logger.info(
        "analysis_confidence",
        session_id=session_id,
        topic=topic[:100],
        confidence=confidence,
    )


def track_error(error_code: str, tool: str | None = None, **extra: Any) -> None:
    """Track error occurrence for monitoring and alerting.

    Args:
        error_code: Machine-readable error code.
        tool: Optional tool name where error occurred.
        **extra: Additional error context.
    """
    logger.error(
        "error_occurred",
        error_code=error_code,
        tool=tool,
        **extra,
    )
