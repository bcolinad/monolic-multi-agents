"""Unit tests for the analysis pipeline — pattern detection and quality tracking."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from src.config import Settings


@pytest.fixture
def analysis_settings() -> Settings:
    """Test settings for analysis."""
    return Settings(
        app_env="local",
        aws_region="us-east-1",
        aws_endpoint_url="http://localhost:4566",
        otel_enabled=False,
        eval_relevancy_threshold=0.7,
        eval_faithfulness_threshold=0.8,
        eval_hallucination_threshold=0.3,
        analysis_min_evaluations=5,
        analysis_window_hours=24,
    )


def _make_eval(
    eval_id: str,
    *,
    relevancy: float = 0.8,
    faithfulness: float = 0.9,
    hallucination: float = 0.1,
    confidence: float = 0.85,
    error: str | None = None,
    session_id: str = "sess-1",
) -> dict[str, Any]:
    """Build a fake evaluation record dict."""
    return {
        "evaluation_id": eval_id,
        "session_id": session_id,
        "user_id": "user-1",
        "query": "test",
        "relevancy_score": str(relevancy),
        "faithfulness_score": str(faithfulness),
        "hallucination_score": str(hallucination),
        "confidence_score": str(confidence),
        "relevancy_passed": relevancy >= 0.7,
        "faithfulness_passed": faithfulness >= 0.8,
        "hallucination_passed": hallucination <= 0.3,
        "error": error,
        "created_at": "2026-01-15T12:00:00Z",
    }


class TestComputeAverages:
    """Tests for _compute_averages()."""

    def test_averages_with_data(self) -> None:
        """Should compute correct averages from evaluation records."""
        from src.self_improvement.analysis.pattern_detector import _compute_averages

        evals = [
            _make_eval("e1", relevancy=0.8, faithfulness=0.9),
            _make_eval("e2", relevancy=0.6, faithfulness=0.7),
        ]
        avgs = _compute_averages(evals)
        assert avgs["relevancy_score"] == 0.7
        assert avgs["faithfulness_score"] == 0.8

    def test_averages_empty_list(self) -> None:
        """Should return zeros for empty list."""
        from src.self_improvement.analysis.pattern_detector import _compute_averages

        avgs = _compute_averages([])
        assert avgs["relevancy_score"] == 0.0


class TestDetectErrorPatterns:
    """Tests for _detect_error_patterns()."""

    def test_groups_errors(self) -> None:
        """Should group by error message and count occurrences."""
        from src.self_improvement.analysis.pattern_detector import _detect_error_patterns

        evals = [
            _make_eval("e1", error="Timeout", session_id="s1"),
            _make_eval("e2", error="Timeout", session_id="s2"),
            _make_eval("e3", error="RateLimit", session_id="s3"),
            _make_eval("e4"),
        ]
        patterns = _detect_error_patterns(evals)
        assert len(patterns) == 2
        assert patterns[0].error_message == "Timeout"
        assert patterns[0].count == 2

    def test_no_errors(self) -> None:
        """Should return empty list when no errors."""
        from src.self_improvement.analysis.pattern_detector import _detect_error_patterns

        evals = [_make_eval("e1"), _make_eval("e2")]
        patterns = _detect_error_patterns(evals)
        assert patterns == []


class TestDetectQualityTrends:
    """Tests for _detect_quality_trends()."""

    def test_improving_trend(self) -> None:
        """Should detect improving trend when current > previous by > 5%."""
        from src.self_improvement.analysis.pattern_detector import _detect_quality_trends

        current = {
            "relevancy_score": 0.85,
            "faithfulness_score": 0.9,
            "hallucination_score": 0.1,
            "confidence_score": 0.9,
        }
        previous = {
            "relevancy_score": 0.7,
            "faithfulness_score": 0.8,
            "hallucination_score": 0.1,
            "confidence_score": 0.85,
        }

        trends = _detect_quality_trends(current, previous)
        relevancy_trend = next(t for t in trends if t.metric_name == "relevancy")
        assert relevancy_trend.direction == "improving"

    def test_declining_trend(self) -> None:
        """Should detect declining trend when current < previous by > 5%."""
        from src.self_improvement.analysis.pattern_detector import _detect_quality_trends

        current = {
            "relevancy_score": 0.5,
            "faithfulness_score": 0.5,
            "hallucination_score": 0.5,
            "confidence_score": 0.5,
        }
        previous = {
            "relevancy_score": 0.8,
            "faithfulness_score": 0.9,
            "hallucination_score": 0.1,
            "confidence_score": 0.9,
        }

        trends = _detect_quality_trends(current, previous)
        relevancy_trend = next(t for t in trends if t.metric_name == "relevancy")
        assert relevancy_trend.direction == "declining"

    def test_stable_trend(self) -> None:
        """Should detect stable trend when delta < 5%."""
        from src.self_improvement.analysis.pattern_detector import _detect_quality_trends

        current = {
            "relevancy_score": 0.81,
            "faithfulness_score": 0.9,
            "hallucination_score": 0.1,
            "confidence_score": 0.85,
        }
        previous = {
            "relevancy_score": 0.8,
            "faithfulness_score": 0.9,
            "hallucination_score": 0.1,
            "confidence_score": 0.85,
        }

        trends = _detect_quality_trends(current, previous)
        relevancy_trend = next(t for t in trends if t.metric_name == "relevancy")
        assert relevancy_trend.direction == "stable"


class TestIdentifyImprovementAreas:
    """Tests for _identify_improvement_areas()."""

    def test_flags_below_threshold(self) -> None:
        """Should flag metrics below threshold as high priority."""
        from src.self_improvement.analysis.pattern_detector import _identify_improvement_areas

        avgs = {"relevancy_score": 0.5, "faithfulness_score": 0.9, "hallucination_score": 0.1}
        evals = [_make_eval("e1", relevancy=0.5)]

        areas = _identify_improvement_areas(avgs, evals)
        high_priority = [a for a in areas if a.priority == "high"]
        assert len(high_priority) >= 1
        assert any(a.metric_name == "relevancy" for a in high_priority)


class TestGenerateAnalysisReport:
    """Tests for generate_analysis_report()."""

    @pytest.mark.asyncio
    async def test_generates_report(self, mock_dynamodb: Any) -> None:
        """Should generate and persist an analysis report."""
        evals = [_make_eval(f"e{i}") for i in range(5)]

        with (
            patch(
                "src.self_improvement.analysis.pattern_detector.list_evaluations_in_time_range",
                return_value=evals,
            ),
            patch(
                "src.self_improvement.analysis.pattern_detector.record_quality_snapshot",
                new_callable=AsyncMock,
            ) as mock_redis,
        ):
            from src.self_improvement.analysis.pattern_detector import generate_analysis_report

            report = await generate_analysis_report(
                prompt_name="research_system",
                window_hours=24,
                created_by="test-user",
            )

        assert report["report_id"]
        assert report["evaluation_count"] == 5
        assert report["prompt_name"] == "research_system"
        assert report["report_type"] == "on_demand"
        mock_redis.assert_called_once()

    @pytest.mark.asyncio
    async def test_report_with_no_evaluations(self, mock_dynamodb: Any) -> None:
        """Should generate report with zeros when no evaluations exist."""
        with (
            patch(
                "src.self_improvement.analysis.pattern_detector.list_evaluations_in_time_range",
                return_value=[],
            ),
            patch(
                "src.self_improvement.analysis.pattern_detector.record_quality_snapshot",
                new_callable=AsyncMock,
            ),
        ):
            from src.self_improvement.analysis.pattern_detector import generate_analysis_report

            report = await generate_analysis_report(prompt_name="test")

        assert report["evaluation_count"] == 0
        assert report["pass_rate"] == "0.0"


class TestAnalysisRepository:
    """Tests for DynamoDB analysis reports repository."""

    def test_put_and_get_report(self, mock_dynamodb: Any) -> None:
        """Should persist and retrieve analysis report."""
        from src.self_improvement.analysis.repository import (
            get_analysis_report,
            put_analysis_report,
        )

        report = {
            "report_id": "report-001",
            "report_type": "on_demand",
            "prompt_name": "research_system",
            "evaluation_count": 10,
            "created_at": "2026-01-15T12:00:00Z",
        }

        put_analysis_report(report)
        result = get_analysis_report("report-001")

        assert result is not None
        assert result["evaluation_count"] == 10

    def test_list_reports_by_prompt(self, mock_dynamodb: Any) -> None:
        """Should filter reports by prompt name."""
        from src.self_improvement.analysis.repository import (
            list_analysis_reports,
            put_analysis_report,
        )

        put_analysis_report(
            {
                "report_id": "r1",
                "report_type": "on_demand",
                "prompt_name": "research_system",
                "created_at": "2026-01-15T12:00:00Z",
            }
        )
        put_analysis_report(
            {
                "report_id": "r2",
                "report_type": "on_demand",
                "prompt_name": "analysis_system",
                "created_at": "2026-01-15T13:00:00Z",
            }
        )

        result = list_analysis_reports(prompt_name="research_system")
        assert len(result) == 1
        assert result[0]["report_id"] == "r1"


class TestQualityTracker:
    """Tests for Redis quality tracker."""

    @pytest.mark.asyncio
    async def test_record_and_retrieve_snapshot(self, fake_redis: Any) -> None:
        """Should record snapshot and retrieve it from Redis."""
        with patch(
            "src.self_improvement.analysis.quality_tracker.get_redis_client",
            return_value=fake_redis,
        ):
            from src.self_improvement.analysis.quality_tracker import (
                get_quality_history,
                record_quality_snapshot,
            )

            await record_quality_snapshot("test_prompt", {"relevancy_score": 0.8, "faithfulness_score": 0.9})
            history = await get_quality_history("test_prompt", hours=1)

        assert len(history) == 1
        assert history[0]["relevancy_score"] == 0.8
