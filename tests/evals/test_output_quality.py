"""LLM evaluation tests using DeepEval.

Metrics: AnswerRelevancy (>=0.7), Faithfulness (>=0.8),
Hallucination (<=0.3), TaskCompletion (>=0.7).

Run with: make test-evals
CI: separate job, continue-on-error: true.
"""

from __future__ import annotations

import pytest


@pytest.mark.evals
class TestOutputQuality:
    """DeepEval LLM evaluation tests.

    These tests evaluate the quality of agent outputs using
    DeepEval metrics. They require a DEEPEVAL_API_KEY and
    are run as a separate, non-blocking CI job.
    """

    @pytest.mark.asyncio
    async def test_answer_relevancy(self) -> None:
        """Agent output should be relevant to the input query.

        Metric: AnswerRelevancy >= 0.7
        TODO: Implement with DeepEval AnswerRelevancyMetric.
        """
        pytest.skip("Requires DEEPEVAL_API_KEY — run with make test-evals")

    @pytest.mark.asyncio
    async def test_faithfulness(self) -> None:
        """Agent output should be faithful to retrieved context.

        Metric: Faithfulness >= 0.8
        TODO: Implement with DeepEval FaithfulnessMetric.
        """
        pytest.skip("Requires DEEPEVAL_API_KEY — run with make test-evals")

    @pytest.mark.asyncio
    async def test_hallucination(self) -> None:
        """Agent output should have low hallucination rate.

        Metric: Hallucination <= 0.3
        TODO: Implement with DeepEval HallucinationMetric.
        """
        pytest.skip("Requires DEEPEVAL_API_KEY — run with make test-evals")

    @pytest.mark.asyncio
    async def test_task_completion(self) -> None:
        """Agent should complete research tasks successfully.

        Metric: TaskCompletion >= 0.7
        TODO: Implement with DeepEval TaskCompletionMetric.
        """
        pytest.skip("Requires DEEPEVAL_API_KEY — run with make test-evals")
