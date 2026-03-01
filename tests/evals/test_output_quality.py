"""LLM evaluation tests using DeepEval.

Metrics: AnswerRelevancy (>=0.7), Faithfulness (>=0.8),
Hallucination (<=0.3).

Each test invokes a real LLM provider (configured via env vars) with the
agent's analysis prompt and evaluates the output quality.

Run with: make test-evals
CI: separate job, continue-on-error: true.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from src.agent.utils import strip_markdown_fences
from src.config import get_settings

# ── Sample research data ─────────────────────────────────────────────────

_TOPIC = "Latest developments in quantum computing hardware"

_RETRIEVAL_CONTEXT = [
    (
        "IBM announced its 1121-qubit Condor processor in December 2025, "
        "marking a major milestone in quantum hardware scaling. The Condor chip "
        "uses a heavy-hex lattice topology and achieves 99.5% two-qubit gate fidelity."
    ),
    (
        "Google's quantum computing team published results showing quantum advantage "
        "in simulating complex molecular interactions, with error rates 10x lower "
        "than previous attempts using new surface code error correction techniques."
    ),
    (
        "The global quantum computing market is projected to reach $65B by 2030, "
        "driven by advances in error correction and hardware scalability. Key players "
        "include IBM, Google, IonQ, and Rigetti Computing."
    ),
]

_CONTEXT_BLOCK = "\n\n".join(f"[Document] {doc}" for doc in _RETRIEVAL_CONTEXT)


def _skip_if_no_deepeval_key() -> None:
    """Skip if DEEPEVAL_API_KEY is not configured."""
    settings = get_settings()
    if not settings.deepeval_api_key:
        pytest.skip("DEEPEVAL_API_KEY not set — run with make test-evals")


def _get_eval_provider() -> tuple[str, str]:
    """Return (provider, model_id) from settings or skip.

    Reads EVAL_LLM_PROVIDER and EVAL_LLM_MODEL_ID env vars.
    Falls back to bedrock with the default Claude model.
    """
    import os

    provider = os.environ.get("EVAL_LLM_PROVIDER", "bedrock")
    model_id = os.environ.get(
        "EVAL_LLM_MODEL_ID",
        "us.anthropic.claude-sonnet-4-20250514-v1:0",
    )
    if not model_id:
        pytest.skip("EVAL_LLM_MODEL_ID not set")
    return provider, model_id


async def _invoke_analysis(provider: str, model_id: str) -> dict[str, Any]:
    """Invoke the real LLM with the analysis prompt and return parsed JSON."""
    from src.agent.prompts import ANALYSIS_PROMPT
    from src.integrations.llm import get_llm_for_provider

    llm = get_llm_for_provider(provider, model_id)
    chain = ANALYSIS_PROMPT | llm
    response = await chain.ainvoke({"topic": _TOPIC, "context": _CONTEXT_BLOCK})

    raw = response.content if isinstance(response.content, str) else str(response.content)
    cleaned = strip_markdown_fences(raw)

    try:
        data: dict[str, Any] = json.loads(cleaned)
    except json.JSONDecodeError:
        data = {"summary": cleaned[:500], "key_findings": []}

    return data


def _build_eval_output(data: dict[str, Any]) -> str:
    """Build a flat text output from analysis JSON for DeepEval evaluation."""
    summary = data.get("summary", "")
    findings = data.get("key_findings", [])
    parts = [summary]
    if findings:
        parts.append("Key findings:")
        parts.extend(f"- {f}" for f in findings)
    return "\n".join(parts)


@pytest.mark.evals
class TestOutputQuality:
    """DeepEval LLM evaluation tests.

    These tests invoke a real LLM provider and evaluate the output
    quality using DeepEval metrics. They require DEEPEVAL_API_KEY
    and valid cloud credentials, and are run as a separate CI job.

    Configure the provider via env vars:
      EVAL_LLM_PROVIDER=bedrock|vertexai
      EVAL_LLM_MODEL_ID=<model-id>
    """

    @pytest.mark.asyncio
    async def test_answer_relevancy(self) -> None:
        """Agent output should be relevant to the input query.

        Metric: AnswerRelevancy >= 0.7
        """
        _skip_if_no_deepeval_key()
        provider, model_id = _get_eval_provider()

        from deepeval import assert_test
        from deepeval.metrics import AnswerRelevancyMetric
        from deepeval.test_case import LLMTestCase

        data = await _invoke_analysis(provider, model_id)
        eval_output = _build_eval_output(data)

        test_case = LLMTestCase(
            input=_TOPIC,
            actual_output=eval_output,
            retrieval_context=_RETRIEVAL_CONTEXT,
        )
        metric = AnswerRelevancyMetric(threshold=0.7)
        assert_test(test_case, [metric])

    @pytest.mark.asyncio
    async def test_faithfulness(self) -> None:
        """Agent output should be faithful to retrieved context.

        Metric: Faithfulness >= 0.8
        """
        _skip_if_no_deepeval_key()
        provider, model_id = _get_eval_provider()

        from deepeval import assert_test
        from deepeval.metrics import FaithfulnessMetric
        from deepeval.test_case import LLMTestCase

        data = await _invoke_analysis(provider, model_id)
        eval_output = _build_eval_output(data)

        test_case = LLMTestCase(
            input=_TOPIC,
            actual_output=eval_output,
            retrieval_context=_RETRIEVAL_CONTEXT,
        )
        metric = FaithfulnessMetric(threshold=0.8)
        assert_test(test_case, [metric])

    @pytest.mark.asyncio
    async def test_hallucination(self) -> None:
        """Agent output should have low hallucination rate.

        Metric: Hallucination <= 0.3
        """
        _skip_if_no_deepeval_key()
        provider, model_id = _get_eval_provider()

        from deepeval import assert_test
        from deepeval.metrics import HallucinationMetric
        from deepeval.test_case import LLMTestCase

        data = await _invoke_analysis(provider, model_id)
        eval_output = _build_eval_output(data)

        test_case = LLMTestCase(
            input=_TOPIC,
            actual_output=eval_output,
            context=_RETRIEVAL_CONTEXT,
        )
        metric = HallucinationMetric(threshold=0.3)
        assert_test(test_case, [metric])
