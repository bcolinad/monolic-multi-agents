"""LLM evaluation tests using DeepEval.

Metrics: AnswerRelevancy (>=0.7), Faithfulness (>=0.8),
Hallucination (<=0.3).

Each test invokes a real LLM provider (configured via env vars) with the
agent's analysis prompt and evaluates the output quality. Uses DeepEval's
native ``AmazonBedrockModel`` or ``GeminiModel`` as judge — no OpenAI key
required.

Run with: make test-evals
CI: separate job, continue-on-error: true.
"""

from __future__ import annotations

import json
import os
from typing import Any

import pytest
import structlog

# ── DeepEval retry tuning (must be set BEFORE importing deepeval) ─────────
# Bedrock throttles aggressively; the defaults (2 attempts, 5s cap) are
# insufficient.  These env vars are read dynamically by DeepEval's
# WaitFromEnv / StopFromEnv at each retry attempt.
os.environ.setdefault("DEEPEVAL_RETRY_MAX_ATTEMPTS", "6")
os.environ.setdefault("DEEPEVAL_RETRY_INITIAL_SECONDS", "3")
os.environ.setdefault("DEEPEVAL_RETRY_EXP_BASE", "2")
os.environ.setdefault("DEEPEVAL_RETRY_JITTER", "5")
os.environ.setdefault("DEEPEVAL_RETRY_CAP_SECONDS", "60")

from src.agents.brain.utils import strip_markdown_fences
from src.config import get_settings

_eval_logger = structlog.get_logger("evals")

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


def _get_eval_provider() -> tuple[str, str]:
    """Return (provider, model_id) from env vars or skip."""
    provider = os.environ.get("EVAL_LLM_PROVIDER", "bedrock")
    model_id = os.environ.get(
        "EVAL_LLM_MODEL_ID",
        "us.anthropic.claude-sonnet-4-20250514-v1:0",
    )
    if not model_id:
        pytest.skip("EVAL_LLM_MODEL_ID not set")
    return provider, model_id


def _build_judge_model(provider: str, model_id: str) -> Any:
    """Build a native DeepEval judge model (no custom wrapper needed).

    Uses DeepEval's ``AmazonBedrockModel`` for Bedrock or ``GeminiModel``
    for Vertex AI, which include built-in retry, structured output, and
    cost tracking.
    """
    settings = get_settings()

    if provider == "bedrock":
        from deepeval.models import AmazonBedrockModel

        return AmazonBedrockModel(
            model_id=model_id,
            region_name=settings.aws_region,
            generation_kwargs={
                "temperature": 0,
                "topP": 0.9,
            },
        )

    if provider == "vertexai":
        from deepeval.models import GeminiModel

        return GeminiModel(
            model_name=model_id,
            project=settings.google_project,
            location=settings.google_location,
            temperature=0,
        )

    pytest.skip(f"Unsupported eval provider: {provider}")


async def _invoke_analysis(
    provider: str,
    model_id: str,
    max_retries: int = 5,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Invoke the real LLM with the analysis prompt and return parsed JSON + metadata.

    Returns:
        Tuple of (parsed_data, metadata) where metadata includes token counts,
        latency, stop reason, and thinking text.
    """
    import asyncio

    from src.agents.brain.prompts import ANALYSIS_PROMPT
    from src.integrations.llm import get_llm_for_provider

    llm = get_llm_for_provider(provider, model_id)
    chain = ANALYSIS_PROMPT | llm

    for attempt in range(1, max_retries + 1):
        try:
            response = await chain.ainvoke({"topic": _TOPIC, "context": _CONTEXT_BLOCK})
            break
        except Exception as exc:
            from src.integrations.llm import is_retryable_llm_error

            if is_retryable_llm_error(exc) and attempt < max_retries:
                await asyncio.sleep(2**attempt)
                continue
            raise

    # Extract metadata
    usage = getattr(response, "usage_metadata", None) or {}
    response_meta = getattr(response, "response_metadata", None) or {}
    input_tokens = usage.get("input_tokens", 0) if isinstance(usage, dict) else 0
    output_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else 0

    thinking_text = ""
    content = getattr(response, "content", None)
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "thinking":
                thinking_text += block.get("thinking", "")

    metadata: dict[str, Any] = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": response_meta.get("latency_ms", 0),
        "stop_reason": response_meta.get("stop_reason", ""),
        "thinking_text": thinking_text,
    }

    _eval_logger.info(
        "eval_llm_response",
        provider=provider,
        model_id=model_id,
        input_tokens=metadata["input_tokens"],
        output_tokens=metadata["output_tokens"],
        latency_ms=metadata["latency_ms"],
        stop_reason=metadata["stop_reason"],
        has_thinking=bool(thinking_text),
    )

    raw = response.content if isinstance(response.content, str) else str(response.content)
    cleaned = strip_markdown_fences(raw)

    try:
        data: dict[str, Any] = json.loads(cleaned)
    except json.JSONDecodeError:
        data = {"summary": cleaned[:500], "key_findings": []}

    return data, metadata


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
    quality using DeepEval metrics. Uses DeepEval's native
    ``AmazonBedrockModel`` / ``GeminiModel`` as judge — no OpenAI key
    required.

    Configure the provider via env vars:
      EVAL_LLM_PROVIDER=bedrock|vertexai
      EVAL_LLM_MODEL_ID=<model-id>
    """

    @pytest.mark.asyncio
    async def test_answer_relevancy(self) -> None:
        """Agent output should be relevant to the input query.

        Metric: AnswerRelevancy >= 0.7
        """
        provider, model_id = _get_eval_provider()
        judge = _build_judge_model(provider, model_id)

        from deepeval import evaluate
        from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
        from deepeval.metrics import AnswerRelevancyMetric
        from deepeval.test_case import LLMTestCase

        data, metadata = await _invoke_analysis(provider, model_id)
        eval_output = _build_eval_output(data)

        test_case = LLMTestCase(
            input=_TOPIC,
            actual_output=eval_output,
            retrieval_context=_RETRIEVAL_CONTEXT,
        )
        metric = AnswerRelevancyMetric(threshold=0.7, model=judge)
        evaluate(
            test_cases=[test_case],
            metrics=[metric],
            async_config=AsyncConfig(run_async=False, max_concurrent=1, throttle_value=5),
            cache_config=CacheConfig(use_cache=True, write_cache=True),
            display_config=DisplayConfig(print_results=False, show_indicator=False, verbose_mode=False),
        )
        assert metric.is_successful(), (
            f"AnswerRelevancy score={metric.score}: {metric.reason} "
            f"[tokens_in={metadata['input_tokens']}, tokens_out={metadata['output_tokens']}, "
            f"latency={metadata['latency_ms']}ms]"
        )

    @pytest.mark.asyncio
    async def test_faithfulness(self) -> None:
        """Agent output should be faithful to retrieved context.

        Metric: Faithfulness >= 0.8
        """
        provider, model_id = _get_eval_provider()
        judge = _build_judge_model(provider, model_id)

        from deepeval import evaluate
        from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
        from deepeval.metrics import FaithfulnessMetric
        from deepeval.test_case import LLMTestCase

        data, metadata = await _invoke_analysis(provider, model_id)
        eval_output = _build_eval_output(data)

        test_case = LLMTestCase(
            input=_TOPIC,
            actual_output=eval_output,
            retrieval_context=_RETRIEVAL_CONTEXT,
        )
        metric = FaithfulnessMetric(threshold=0.8, model=judge)
        evaluate(
            test_cases=[test_case],
            metrics=[metric],
            async_config=AsyncConfig(run_async=False, max_concurrent=1, throttle_value=5),
            cache_config=CacheConfig(use_cache=True, write_cache=True),
            display_config=DisplayConfig(print_results=False, show_indicator=False, verbose_mode=False),
        )
        assert metric.is_successful(), (
            f"Faithfulness score={metric.score}: {metric.reason} "
            f"[tokens_in={metadata['input_tokens']}, tokens_out={metadata['output_tokens']}, "
            f"latency={metadata['latency_ms']}ms]"
        )

    @pytest.mark.asyncio
    async def test_hallucination(self) -> None:
        """Agent output should have low hallucination rate.

        Metric: Hallucination <= 0.3
        """
        provider, model_id = _get_eval_provider()
        judge = _build_judge_model(provider, model_id)

        from deepeval import evaluate
        from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
        from deepeval.metrics import HallucinationMetric
        from deepeval.test_case import LLMTestCase

        data, metadata = await _invoke_analysis(provider, model_id)
        eval_output = _build_eval_output(data)

        test_case = LLMTestCase(
            input=_TOPIC,
            actual_output=eval_output,
            context=_RETRIEVAL_CONTEXT,
        )
        metric = HallucinationMetric(threshold=0.3, model=judge)
        evaluate(
            test_cases=[test_case],
            metrics=[metric],
            async_config=AsyncConfig(run_async=False, max_concurrent=1, throttle_value=5),
            cache_config=CacheConfig(use_cache=True, write_cache=True),
            display_config=DisplayConfig(print_results=False, show_indicator=False, verbose_mode=False),
        )
        assert metric.is_successful(), (
            f"Hallucination score={metric.score}: {metric.reason} "
            f"[tokens_in={metadata['input_tokens']}, tokens_out={metadata['output_tokens']}, "
            f"latency={metadata['latency_ms']}ms]"
        )

    @pytest.mark.asyncio
    async def test_response_metadata_captured(self) -> None:
        """Metadata dict should contain expected keys after invocation."""
        provider, model_id = _get_eval_provider()

        _, metadata = await _invoke_analysis(provider, model_id)

        expected_keys = {"input_tokens", "output_tokens", "latency_ms", "stop_reason", "thinking_text"}
        assert expected_keys == set(metadata.keys()), f"Unexpected metadata keys: {set(metadata.keys())}"
        assert isinstance(metadata["input_tokens"], int)
        assert isinstance(metadata["output_tokens"], int)
