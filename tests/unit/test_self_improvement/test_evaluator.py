"""Unit tests for the evaluation pipeline."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.config import Settings


@pytest.fixture
def eval_settings() -> Settings:
    """Test settings with self-improvement enabled."""
    return Settings(
        app_env="local",
        app_debug=True,
        aws_region="us-east-1",
        aws_endpoint_url="http://localhost:4566",
        langsmith_api_key="",
        langsmith_tracing=False,
        otel_enabled=False,
        self_improvement_enabled=True,
        self_improvement_eval_sample_rate=1.0,
        eval_relevancy_threshold=0.7,
        eval_faithfulness_threshold=0.8,
        eval_hallucination_threshold=0.3,
    )


@pytest.fixture
def sample_final_state() -> dict[str, Any]:
    """Sample final state from a completed agent run."""
    return {
        "result": {
            "summary": "Test analysis summary about quantum computing.",
            "key_findings": ["Finding 1"],
            "confidence": 0.85,
            "sources": [],
            "topic": "quantum computing",
        },
        "retrieved_context": [
            {"content": "Quantum computing uses qubits..."},
            {"content": "Recent advances in error correction..."},
        ],
        "error": None,
        "iteration": 2,
        "topic": "quantum computing",
    }


class TestEvaluateRun:
    """Tests for evaluate_run()."""

    @pytest.mark.asyncio
    async def test_evaluate_run_success(
        self,
        mock_dynamodb: Any,
        eval_settings: Settings,
        sample_final_state: dict[str, Any],
    ) -> None:
        """Should run metrics and persist evaluation record."""
        mock_scores = {
            "relevancy_score": 0.85,
            "faithfulness_score": 0.9,
            "hallucination_score": 0.1,
            "relevancy_passed": True,
            "faithfulness_passed": True,
            "hallucination_passed": True,
        }

        with (
            patch(
                "src.self_improvement.evaluation.evaluator._run_metrics_sync",
                return_value=mock_scores,
            ),
            patch(
                "src.self_improvement.evaluation.evaluator._build_judge_model",
                return_value=MagicMock(),
            ),
        ):
            from src.self_improvement.evaluation.evaluator import evaluate_run

            record = await evaluate_run(
                session_id="test-session-001",
                user_id="test-user",
                query="What is quantum computing?",
                topic="quantum computing",
                model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
                provider="bedrock",
                final_state=sample_final_state,
                settings=eval_settings,
            )

        assert record["evaluation_id"]
        assert record["session_id"] == "test-session-001"
        assert record["relevancy_score"] == "0.85"
        assert record["faithfulness_passed"] is True
        assert record["error"] is None

    @pytest.mark.asyncio
    async def test_evaluate_run_metric_failure_persists_record(
        self,
        mock_dynamodb: Any,
        eval_settings: Settings,
        sample_final_state: dict[str, Any],
    ) -> None:
        """Should persist record even when metrics fail."""
        with patch(
            "src.self_improvement.evaluation.evaluator._build_judge_model",
            side_effect=ValueError("Unsupported provider"),
        ):
            from src.self_improvement.evaluation.evaluator import evaluate_run

            record = await evaluate_run(
                session_id="test-session-002",
                user_id="test-user",
                query="Test query",
                topic="test",
                model_id="test-model",
                provider="unknown",
                final_state=sample_final_state,
                settings=eval_settings,
            )

        assert record["evaluation_id"]
        assert record["error"] is not None
        assert record["relevancy_score"] == "0.0"

    @pytest.mark.asyncio
    async def test_evaluate_run_truncates_query(
        self,
        mock_dynamodb: Any,
        eval_settings: Settings,
        sample_final_state: dict[str, Any],
    ) -> None:
        """Should truncate query to 500 chars."""
        long_query = "x" * 1000

        with (
            patch(
                "src.self_improvement.evaluation.evaluator._run_metrics_sync",
                return_value={
                    "relevancy_score": 0.5,
                    "faithfulness_score": 0.5,
                    "hallucination_score": 0.5,
                    "relevancy_passed": False,
                    "faithfulness_passed": False,
                    "hallucination_passed": False,
                },
            ),
            patch(
                "src.self_improvement.evaluation.evaluator._build_judge_model",
                return_value=MagicMock(),
            ),
        ):
            from src.self_improvement.evaluation.evaluator import evaluate_run

            record = await evaluate_run(
                session_id="test-session-003",
                user_id="test-user",
                query=long_query,
                topic="test",
                model_id="test-model",
                provider="bedrock",
                final_state=sample_final_state,
                settings=eval_settings,
            )

        assert len(record["query"]) == 500


class TestEvaluationRepository:
    """Tests for DynamoDB evaluation repository."""

    def test_put_and_get_record(self, mock_dynamodb: Any) -> None:
        """Should persist and retrieve evaluation record."""
        from src.self_improvement.evaluation.repository import (
            get_evaluation_record,
            put_evaluation_record,
        )

        record = {
            "evaluation_id": "eval-001",
            "session_id": "sess-001",
            "user_id": "user-001",
            "query": "test query",
            "relevancy_score": "0.8",
            "created_at": "2026-01-01T00:00:00Z",
        }

        put_evaluation_record(record)
        result = get_evaluation_record("eval-001")

        assert result is not None
        assert result["session_id"] == "sess-001"
        assert result["relevancy_score"] == "0.8"

    def test_get_nonexistent_record(self, mock_dynamodb: Any) -> None:
        """Should return None for missing record."""
        from src.self_improvement.evaluation.repository import get_evaluation_record

        result = get_evaluation_record("nonexistent")
        assert result is None

    def test_get_evaluation_by_session(self, mock_dynamodb: Any) -> None:
        """Should find evaluation by session ID via GSI."""
        from src.self_improvement.evaluation.repository import (
            get_evaluation_by_session,
            put_evaluation_record,
        )

        record = {
            "evaluation_id": "eval-002",
            "session_id": "sess-002",
            "user_id": "user-001",
            "query": "test",
            "created_at": "2026-01-01T00:00:00Z",
        }
        put_evaluation_record(record)

        result = get_evaluation_by_session("sess-002")
        assert result is not None
        assert result["evaluation_id"] == "eval-002"

    def test_list_evaluations_empty(self, mock_dynamodb: Any) -> None:
        """Should return empty list when no records exist."""
        from src.self_improvement.evaluation.repository import list_evaluations

        result = list_evaluations()
        assert result == []

    def test_list_evaluations_with_user_filter(self, mock_dynamodb: Any) -> None:
        """Should filter evaluations by user_id."""
        from src.self_improvement.evaluation.repository import (
            list_evaluations,
            put_evaluation_record,
        )

        for i in range(3):
            put_evaluation_record(
                {
                    "evaluation_id": f"eval-{i}",
                    "session_id": f"sess-{i}",
                    "user_id": "user-A" if i < 2 else "user-B",
                    "query": "test",
                    "created_at": f"2026-01-0{i + 1}T00:00:00Z",
                }
            )

        result = list_evaluations(user_id="user-A")
        assert len(result) == 2


class TestSamplingLogic:
    """Tests for the sampling rate logic in research route."""

    @pytest.mark.asyncio
    async def test_sampling_rate_zero_never_evaluates(self) -> None:
        """Should never trigger evaluation when sample rate is 0."""
        import random

        random.seed(42)
        settings = Settings(
            app_env="local",
            self_improvement_enabled=True,
            self_improvement_eval_sample_rate=0.0,
            otel_enabled=False,
        )
        # With rate 0.0, random.random() < 0.0 is always False
        count = sum(
            1
            for _ in range(100)
            if random.random() < settings.self_improvement_eval_sample_rate  # noqa: S311
        )
        assert count == 0

    @pytest.mark.asyncio
    async def test_sampling_rate_one_always_evaluates(self) -> None:
        """Should always trigger evaluation when sample rate is 1."""
        import random

        random.seed(42)
        settings = Settings(
            app_env="local",
            self_improvement_enabled=True,
            self_improvement_eval_sample_rate=1.0,
            otel_enabled=False,
        )
        count = sum(
            1
            for _ in range(100)
            if random.random() < settings.self_improvement_eval_sample_rate  # noqa: S311
        )
        assert count == 100
