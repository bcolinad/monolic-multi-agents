"""LLM evaluation tests using DeepEval.

Metrics: AnswerRelevancy (>=0.7), Faithfulness (>=0.8),
Hallucination (<=0.3).

Run with: make test-evals
CI: separate job, continue-on-error: true.
"""

from __future__ import annotations

import os

import pytest


def _skip_if_no_api_key() -> None:
    """Skip the test gracefully if DEEPEVAL_API_KEY is not set."""
    if not os.environ.get("DEEPEVAL_API_KEY"):
        pytest.skip("DEEPEVAL_API_KEY not set — run with make test-evals")


# Sample test data for evaluation
_INPUT = "What are the latest developments in quantum computing?"
_ACTUAL_OUTPUT = (
    "Quantum computing has seen significant advances in 2025-2026. "
    "IBM achieved a 1121-qubit processor with the Condor chip. "
    "Error correction rates improved 10x through new surface code techniques. "
    "Google demonstrated quantum advantage in molecular simulation tasks."
)
_RETRIEVAL_CONTEXT = [
    "IBM announced its 1121-qubit Condor processor in December 2025, "
    "marking a major milestone in quantum hardware scaling.",
    "Google's quantum computing team published results showing quantum "
    "advantage in simulating complex molecular interactions, with error "
    "rates 10x lower than previous attempts using new surface codes.",
    "The global quantum computing market is projected to reach $65B by 2030, "
    "driven by advances in error correction and hardware scalability.",
]
_EXPECTED_OUTPUT = (
    "A summary of recent quantum computing developments including "
    "hardware advances by IBM, error correction improvements, and "
    "demonstrations of quantum advantage by Google."
)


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
        """
        _skip_if_no_api_key()

        from deepeval import assert_test
        from deepeval.metrics import AnswerRelevancyMetric
        from deepeval.test_case import LLMTestCase

        test_case = LLMTestCase(
            input=_INPUT,
            actual_output=_ACTUAL_OUTPUT,
            retrieval_context=_RETRIEVAL_CONTEXT,
        )
        metric = AnswerRelevancyMetric(threshold=0.7)
        assert_test(test_case, [metric])

    @pytest.mark.asyncio
    async def test_faithfulness(self) -> None:
        """Agent output should be faithful to retrieved context.

        Metric: Faithfulness >= 0.8
        """
        _skip_if_no_api_key()

        from deepeval import assert_test
        from deepeval.metrics import FaithfulnessMetric
        from deepeval.test_case import LLMTestCase

        test_case = LLMTestCase(
            input=_INPUT,
            actual_output=_ACTUAL_OUTPUT,
            retrieval_context=_RETRIEVAL_CONTEXT,
        )
        metric = FaithfulnessMetric(threshold=0.8)
        assert_test(test_case, [metric])

    @pytest.mark.asyncio
    async def test_hallucination(self) -> None:
        """Agent output should have low hallucination rate.

        Metric: Hallucination <= 0.3
        """
        _skip_if_no_api_key()

        from deepeval import assert_test
        from deepeval.metrics import HallucinationMetric
        from deepeval.test_case import LLMTestCase

        test_case = LLMTestCase(
            input=_INPUT,
            actual_output=_ACTUAL_OUTPUT,
            context=_RETRIEVAL_CONTEXT,
        )
        metric = HallucinationMetric(threshold=0.3)
        assert_test(test_case, [metric])
