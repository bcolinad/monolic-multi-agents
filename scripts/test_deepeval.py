#!/usr/bin/env python3
"""Standalone diagnostic script for DeepEval integration.

Invokes a real LLM provider (Bedrock or Vertex AI) via the agent's analysis
prompt, then evaluates the output with DeepEval metrics using the SAME
provider's native DeepEval model as the judge (no OpenAI key required).

Uses ``evaluate()`` with ``AsyncConfig`` for rate-limit handling and
``CacheConfig`` for development caching, per DeepEval best practices.

Usage:
    uv run python scripts/test_deepeval.py bedrock us.anthropic.claude-sonnet-4-20250514-v1:0
    uv run python scripts/test_deepeval.py vertexai gemini-2.0-flash

Exit codes:
    0 — all checks passed
    1 — one or more checks failed
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from typing import Any

# ── DeepEval retry tuning (must be set BEFORE importing deepeval) ─────────
# Bedrock throttles aggressively; the defaults (2 attempts, 5s cap) are
# insufficient.  These env vars are read dynamically by DeepEval's
# WaitFromEnv / StopFromEnv at each retry attempt.
os.environ.setdefault("DEEPEVAL_RETRY_MAX_ATTEMPTS", "6")
os.environ.setdefault("DEEPEVAL_RETRY_INITIAL_SECONDS", "3")
os.environ.setdefault("DEEPEVAL_RETRY_EXP_BASE", "2")
os.environ.setdefault("DEEPEVAL_RETRY_JITTER", "5")
os.environ.setdefault("DEEPEVAL_RETRY_CAP_SECONDS", "60")

from src.config import get_settings

# ── Sample research data (grounded context for evaluation) ────────────────

SAMPLE_TOPIC = "Latest developments in quantum computing hardware"

SAMPLE_RETRIEVAL_CONTEXT = [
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

SAMPLE_CONTEXT_BLOCK = "\n\n".join(
    f"[Document] {doc}" for doc in SAMPLE_RETRIEVAL_CONTEXT
)


def _print_header(provider: str, model_id: str) -> None:
    settings = get_settings()
    print("=" * 60)  # noqa: T201
    print("  DeepEval — LLM Output Quality Diagnostic")  # noqa: T201
    print("=" * 60)  # noqa: T201
    print(f"  Provider  : {provider}")  # noqa: T201
    print(f"  Model     : {model_id}")  # noqa: T201
    print(f"  Judge     : {provider} native model (no OpenAI key needed)")  # noqa: T201
    print(f"  Topic     : {SAMPLE_TOPIC[:50]}...")  # noqa: T201
    dashboard_status = "will push to Confident AI" if settings.deepeval_api_key else "local only (no API key)"
    print(f"  Dashboard : {dashboard_status}")  # noqa: T201
    print()  # noqa: T201


def _build_judge_model(provider: str, model_id: str) -> Any:
    """Build a DeepEval native judge model for the given provider.

    Uses DeepEval's first-class ``AmazonBedrockModel`` or ``GeminiModel``
    rather than a custom ``DeepEvalBaseLLM`` wrapper. These native models
    have built-in retry, structured output, and cost tracking.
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

    print(f"  FAIL — Unsupported provider: {provider}")  # noqa: T201
    print("  Supported: bedrock, vertexai")  # noqa: T201
    sys.exit(1)


async def _invoke_llm(provider: str, model_id: str, max_retries: int = 5) -> str:
    """Call the real LLM with the analysis prompt and sample context.

    Retries with exponential backoff on ThrottlingException from Bedrock.
    """
    from src.agent.prompts import ANALYSIS_PROMPT
    from src.agent.utils import strip_markdown_fences
    from src.integrations.llm import get_llm_for_provider

    llm = get_llm_for_provider(provider, model_id)
    chain = ANALYSIS_PROMPT | llm

    for attempt in range(1, max_retries + 1):
        try:
            response = await chain.ainvoke({
                "topic": SAMPLE_TOPIC,
                "context": SAMPLE_CONTEXT_BLOCK,
            })
            raw = response.content if isinstance(response.content, str) else str(response.content)
            return strip_markdown_fences(raw)
        except Exception as exc:
            from src.integrations.llm import is_retryable_llm_error

            if is_retryable_llm_error(exc):
                if attempt < max_retries:
                    wait = 2**attempt
                    print(f"  THROTTLED (attempt {attempt}/{max_retries}), retrying in {wait}s ...")  # noqa: T201
                    await asyncio.sleep(wait)
                    continue
            raise


def _validate_json_structure(output: str) -> dict[str, object] | None:
    """Check that the LLM output is valid JSON with expected keys."""
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return None

    expected_keys = {"summary", "key_findings", "confidence"}
    missing = expected_keys - set(data.keys())
    if missing:
        print(f"  WARN — Missing keys in JSON: {missing}")  # noqa: T201
    return data  # type: ignore[no-any-return,return-value]


def _run_deepeval_metrics(
    topic: str,
    actual_output: str,
    retrieval_context: list[str],
    judge_model: Any,
) -> list[str]:
    """Run DeepEval metrics using ``evaluate()`` with rate-limit handling.

    Uses ``AsyncConfig`` with conservative concurrency to avoid
    ThrottlingException from cloud providers, and ``CacheConfig`` for
    development caching.
    """
    from deepeval import evaluate
    from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
    from deepeval.metrics import (
        AnswerRelevancyMetric,
        FaithfulnessMetric,
        HallucinationMetric,
    )
    from deepeval.test_case import LLMTestCase

    errors: list[str] = []

    # Build test cases — Hallucination uses ``context``, others use ``retrieval_context``
    relevancy_case = LLMTestCase(
        input=topic,
        actual_output=actual_output,
        retrieval_context=retrieval_context,
    )
    faithfulness_case = LLMTestCase(
        input=topic,
        actual_output=actual_output,
        retrieval_context=retrieval_context,
    )
    hallucination_case = LLMTestCase(
        input=topic,
        actual_output=actual_output,
        context=retrieval_context,
    )

    # Metrics with native judge model — no OpenAI key needed
    metrics_with_cases: list[tuple[str, Any, LLMTestCase]] = [
        (
            "AnswerRelevancy (>= 0.7)",
            AnswerRelevancyMetric(threshold=0.7, model=judge_model),
            relevancy_case,
        ),
        (
            "Faithfulness    (>= 0.8)",
            FaithfulnessMetric(threshold=0.8, model=judge_model),
            faithfulness_case,
        ),
        (
            "Hallucination   (<= 0.3)",
            HallucinationMetric(threshold=0.3, model=judge_model),
            hallucination_case,
        ),
    ]

    # Run each metric individually with evaluate().
    # Key settings to avoid Bedrock ThrottlingException:
    #   - run_async=False: prevents internal concurrent LLM calls per metric
    #   - max_concurrent=1: safety net even if async is toggled
    #   - Inter-metric delay: lets Bedrock rate-limit window recover
    for i, (name, metric, test_case) in enumerate(metrics_with_cases):
        if i > 0:
            print("  (waiting 5s between metrics to avoid throttling)")  # noqa: T201
            time.sleep(5)
        try:
            evaluate(
                test_cases=[test_case],
                metrics=[metric],
                async_config=AsyncConfig(
                    run_async=False,
                    max_concurrent=1,
                    throttle_value=5,
                ),
                cache_config=CacheConfig(
                    use_cache=True,
                    write_cache=True,
                ),
                display_config=DisplayConfig(
                    print_results=False,
                    show_indicator=False,
                    verbose_mode=False,
                ),
            )
            # Check results
            score = metric.score
            passed = metric.is_successful()
            status = "PASS" if passed else "FAIL"
            score_str = f"{score:.2f}" if score is not None else "N/A"
            print(f"  [{status}] {name}  score={score_str}")  # noqa: T201
            if not passed:
                reason = getattr(metric, "reason", "below threshold")
                print(f"         reason: {reason}")  # noqa: T201
                errors.append(f"{name}: score={score_str}")
        except Exception as exc:
            print(f"  [FAIL] {name}  error: {exc}")  # noqa: T201
            errors.append(f"{name}: {exc}")

    return errors


def main() -> int:
    """Run the full DeepEval diagnostic against a real LLM provider."""
    if len(sys.argv) < 3:
        print("Usage: uv run python scripts/test_deepeval.py <provider> <model_id>")  # noqa: T201
        print()  # noqa: T201
        print("  Providers: bedrock, vertexai")  # noqa: T201
        print("  Judge: uses the provider's native DeepEval model (no OpenAI key needed)")  # noqa: T201
        print()  # noqa: T201
        print("  Examples:")  # noqa: T201
        print("    uv run python scripts/test_deepeval.py bedrock us.anthropic.claude-sonnet-4-20250514-v1:0")  # noqa: T201
        print("    uv run python scripts/test_deepeval.py vertexai gemini-2.0-flash")  # noqa: T201
        return 1

    provider = sys.argv[1]
    model_id = sys.argv[2]

    # Forward API key to env so DeepEval pushes results to Confident AI
    settings = get_settings()
    if settings.deepeval_api_key:
        os.environ["DEEPEVAL_API_KEY"] = settings.deepeval_api_key

    _print_header(provider, model_id)

    # ── 1. Check DeepEval API key ─────────────────────────
    print("[1] Checking DeepEval API key ...")  # noqa: T201
    if not settings.deepeval_api_key:
        print("  WARN — DEEPEVAL_API_KEY not set (dashboard logging disabled)")  # noqa: T201
        print("  Metrics will still run locally using your provider as judge")  # noqa: T201
    else:
        print("  OK — DEEPEVAL_API_KEY is set (results will push to Confident AI)")  # noqa: T201

    # ── 2. Check DeepEval imports ─────────────────────────
    print()  # noqa: T201
    print("[2] Checking DeepEval installation ...")  # noqa: T201
    try:
        from deepeval.metrics import (  # noqa: F401
            AnswerRelevancyMetric,
            FaithfulnessMetric,
            HallucinationMetric,
        )
        from deepeval.test_case import LLMTestCase  # noqa: F401

        print("  OK — deepeval imported successfully")  # noqa: T201
    except ImportError as exc:
        print(f"  FAIL — Cannot import deepeval: {exc}")  # noqa: T201
        print("  Install with: uv sync --group dev")  # noqa: T201
        return 1

    # ── 3. Build native judge model ───────────────────────
    print()  # noqa: T201
    print(f"[3] Building native DeepEval judge ({provider}/{model_id}) ...")  # noqa: T201
    try:
        judge_model = _build_judge_model(provider, model_id)
        model_name = judge_model.get_model_name()
        print(f"  OK — Native judge model: {model_name}")  # noqa: T201
    except Exception as exc:
        print(f"  FAIL — Could not build judge: {type(exc).__name__}: {exc}")  # noqa: T201
        return 1

    # ── 4. Invoke LLM ────────────────────────────────────
    print()  # noqa: T201
    print(f"[4] Invoking {provider} ({model_id}) with analysis prompt ...")  # noqa: T201
    try:
        actual_output = asyncio.run(_invoke_llm(provider, model_id))
    except Exception as exc:
        print(f"  FAIL — LLM invocation failed: {type(exc).__name__}: {exc}")  # noqa: T201
        return 1

    # ── 5. Validate JSON structure ────────────────────────
    print()  # noqa: T201
    print("[5] Validating LLM output structure ...")  # noqa: T201
    data = _validate_json_structure(actual_output)
    if data is None:
        print("  FAIL — Output is not valid JSON")  # noqa: T201
        print(f"  Raw output (first 300 chars): {actual_output[:300]}")  # noqa: T201
        return 1

    summary = data.get("summary", "")
    findings = data.get("key_findings", [])
    confidence = data.get("confidence", 0)
    findings_list = findings if isinstance(findings, list) else []
    print(f"  OK — Valid JSON with {len(findings_list)} findings, confidence={confidence}")  # noqa: T201
    print(f"  Summary: {str(summary)[:120]}...")  # noqa: T201

    # ── 6. Run DeepEval metrics ───────────────────────────
    print()  # noqa: T201
    print(f"[6] Running DeepEval metrics (native judge: {provider}/{model_id}) ...")  # noqa: T201
    print("  Using evaluate() with AsyncConfig(run_async=False, max_concurrent=1)")  # noqa: T201
    print()  # noqa: T201
    eval_output = f"{summary}\n\nKey findings:\n" + "\n".join(
        f"- {f}" for f in (findings if isinstance(findings, list) else [])
    )

    errors = _run_deepeval_metrics(
        topic=SAMPLE_TOPIC,
        actual_output=eval_output,
        retrieval_context=SAMPLE_RETRIEVAL_CONTEXT,
        judge_model=judge_model,
    )

    # ── Summary ───────────────────────────────────────────
    print()  # noqa: T201
    if errors:
        print(f"{'=' * 60}")  # noqa: T201
        print(f"  {len(errors)} metric(s) below threshold:")  # noqa: T201
        for err in errors:
            print(f"    - {err}")  # noqa: T201
        print(f"{'=' * 60}")  # noqa: T201
        return 1

    print(f"{'=' * 60}")  # noqa: T201
    print(f"  All DeepEval checks passed for {provider}/{model_id}!")  # noqa: T201
    print(f"{'=' * 60}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
