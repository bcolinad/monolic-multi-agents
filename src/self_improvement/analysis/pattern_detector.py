"""Analyze evaluations to detect error patterns, quality trends, and improvement areas."""

from __future__ import annotations

import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from ulid import ULID

from src.config import get_settings
from src.observability.otel_metrics import self_improvement_analysis_report_count
from src.self_improvement.analysis.quality_tracker import record_quality_snapshot
from src.self_improvement.analysis.repository import put_analysis_report
from src.self_improvement.evaluation.repository import list_evaluations_in_time_range
from src.self_improvement.types import (
    ErrorPattern,
    ImprovementArea,
    QualityTrend,
)

logger = structlog.get_logger(__name__)

_METRIC_KEYS = ["relevancy_score", "faithfulness_score", "hallucination_score", "confidence_score"]


def _serialize_for_dynamodb(obj: Any) -> Any:
    """Recursively convert floats to strings for DynamoDB compatibility."""
    if isinstance(obj, float):
        return str(obj)
    if isinstance(obj, dict):
        return {k: _serialize_for_dynamodb(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize_for_dynamodb(item) for item in obj]
    return obj


def _safe_float(value: Any) -> float:
    """Convert a DynamoDB number/string to float, defaulting to 0.0."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _compute_averages(evaluations: list[dict[str, Any]]) -> dict[str, float]:
    """Compute average scores from a list of evaluation records."""
    if not evaluations:
        return {k: 0.0 for k in _METRIC_KEYS}

    totals = {k: 0.0 for k in _METRIC_KEYS}
    for ev in evaluations:
        for k in _METRIC_KEYS:
            totals[k] += _safe_float(ev.get(k, 0))

    count = len(evaluations)
    return {k: round(v / count, 4) for k, v in totals.items()}


def _detect_error_patterns(evaluations: list[dict[str, Any]]) -> list[ErrorPattern]:
    """Group evaluations by error field and return top-5 patterns."""
    error_groups: dict[str, list[str]] = {}
    for ev in evaluations:
        error = ev.get("error")
        if error:
            if error not in error_groups:
                error_groups[error] = []
            error_groups[error].append(ev.get("session_id", ""))

    counter = Counter({msg: len(sids) for msg, sids in error_groups.items()})
    patterns: list[ErrorPattern] = []
    for msg, count in counter.most_common(5):
        patterns.append(
            ErrorPattern(
                error_message=msg,
                count=count,
                example_session_ids=error_groups[msg][:5],
            )
        )
    return patterns


def _detect_quality_trends(
    current_avgs: dict[str, float],
    previous_avgs: dict[str, float],
) -> list[QualityTrend]:
    """Compare current vs previous window averages to detect trends."""
    trends: list[QualityTrend] = []
    for key in _METRIC_KEYS:
        current = current_avgs.get(key, 0.0)
        previous = previous_avgs.get(key, 0.0)
        delta = round(current - previous, 4)

        if abs(delta) < 0.05:
            direction = "stable"
        elif delta > 0:
            direction = "improving"
        else:
            direction = "declining"

        trends.append(
            QualityTrend(
                metric_name=key.replace("_score", ""),
                current_avg=current,
                previous_avg=previous,
                delta=delta,
                direction=direction,
            )
        )
    return trends


def _identify_improvement_areas(
    averages: dict[str, float],
    evaluations: list[dict[str, Any]],
) -> list[ImprovementArea]:
    """Identify metrics below threshold and flag for improvement."""
    settings = get_settings()
    thresholds = {
        "relevancy_score": settings.eval_relevancy_threshold,
        "faithfulness_score": settings.eval_faithfulness_threshold,
        "hallucination_score": settings.eval_hallucination_threshold,
    }

    # Compute pass rate
    total = len(evaluations)
    passed = sum(
        1
        for ev in evaluations
        if ev.get("relevancy_passed") and ev.get("faithfulness_passed") and ev.get("hallucination_passed")
    )
    pass_rate = (passed / total) if total else 0.0

    areas: list[ImprovementArea] = []
    for key, threshold in thresholds.items():
        avg = averages.get(key, 0.0)
        metric_name = key.replace("_score", "")
        if avg < threshold:
            areas.append(
                ImprovementArea(
                    metric_name=metric_name,
                    current_avg=avg,
                    threshold=threshold,
                    priority="high",
                    description=f"{metric_name} average ({avg:.2f}) is below threshold ({threshold})",
                )
            )
        elif pass_rate < 0.9:
            areas.append(
                ImprovementArea(
                    metric_name=metric_name,
                    current_avg=avg,
                    threshold=threshold,
                    priority="medium",
                    description=f"Overall pass rate ({pass_rate:.0%}) below 90% — {metric_name} may contribute",
                )
            )
    return areas


async def generate_analysis_report(
    *,
    prompt_name: str = "",
    window_hours: int | None = None,
    report_type: str = "on_demand",
    created_by: str = "",
) -> dict[str, Any]:
    """Generate an analysis report from evaluations in the given time window.

    Fetches evaluations, computes aggregates, detects patterns/trends,
    persists the report to DynamoDB, and records a quality snapshot in Redis.

    Returns:
        The analysis report dict.
    """
    settings = get_settings()
    hours = window_hours or settings.analysis_window_hours
    now = datetime.now(tz=UTC)
    window_end = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    window_start = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Fetch current window evaluations
    current_evals = list_evaluations_in_time_range(window_start, window_end)

    # Fetch previous window for trend comparison
    prev_start = (now - timedelta(hours=hours * 2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    previous_evals = list_evaluations_in_time_range(prev_start, window_start)

    current_avgs = _compute_averages(current_evals)
    previous_avgs = _compute_averages(previous_evals)

    error_patterns = _detect_error_patterns(current_evals)
    quality_trends = _detect_quality_trends(current_avgs, previous_avgs)
    improvement_areas = _identify_improvement_areas(current_avgs, current_evals)

    # Compute pass rate
    total = len(current_evals)
    passed = sum(
        1
        for ev in current_evals
        if ev.get("relevancy_passed") and ev.get("faithfulness_passed") and ev.get("hallucination_passed")
    )
    pass_rate = round((passed / total), 4) if total else 0.0

    report_id = str(ULID())
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    report: dict[str, Any] = {
        "report_id": report_id,
        "report_type": report_type,
        "time_window_start": window_start,
        "time_window_end": window_end,
        "evaluation_count": total,
        "prompt_name": prompt_name,
        "avg_relevancy": str(current_avgs.get("relevancy_score", 0.0)),
        "avg_faithfulness": str(current_avgs.get("faithfulness_score", 0.0)),
        "avg_hallucination": str(current_avgs.get("hallucination_score", 0.0)),
        "avg_confidence": str(current_avgs.get("confidence_score", 0.0)),
        "pass_rate": str(pass_rate),
        "error_patterns": _serialize_for_dynamodb([p.model_dump() for p in error_patterns]),
        "quality_trends": _serialize_for_dynamodb([t.model_dump() for t in quality_trends]),
        "improvement_areas": _serialize_for_dynamodb([a.model_dump() for a in improvement_areas]),
        "created_at": created_at,
        "created_by": created_by,
    }

    put_analysis_report(report)

    # Record quality snapshot in Redis
    await record_quality_snapshot(
        prompt_name or "global",
        current_avgs,
    )

    self_improvement_analysis_report_count.add(1, {"report_type": report_type})

    logger.info(
        "analysis_report_generated",
        report_id=report_id,
        evaluation_count=total,
        pass_rate=pass_rate,
    )

    return report
