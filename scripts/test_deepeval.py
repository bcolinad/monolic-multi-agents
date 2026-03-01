#!/usr/bin/env python3
"""Standalone diagnostic script for DeepEval integration.

Invokes a real LLM provider (Bedrock or Vertex AI) via the agent's analysis
prompt, then evaluates the output with DeepEval metrics.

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
import sys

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
    print(f"  Provider : {provider}")  # noqa: T201
    print(f"  Model    : {model_id}")  # noqa: T201
    print(f"  Topic    : {SAMPLE_TOPIC[:50]}...")  # noqa: T201
    print(f"  DeepEval : {'configured' if settings.deepeval_api_key else 'NOT configured'}")  # noqa: T201
    print()  # noqa: T201


async def _invoke_llm(provider: str, model_id: str) -> str:
    """Call the real LLM with the analysis prompt and sample context."""
    from src.agent.prompts import ANALYSIS_PROMPT
    from src.agent.utils import strip_markdown_fences
    from src.integrations.llm import get_llm_for_provider

    llm = get_llm_for_provider(provider, model_id)
    chain = ANALYSIS_PROMPT | llm
    response = await chain.ainvoke({
        "topic": SAMPLE_TOPIC,
        "context": SAMPLE_CONTEXT_BLOCK,
    })
    raw = response.content if isinstance(response.content, str) else str(response.content)
    return strip_markdown_fences(raw)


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
    return data  # type: ignore[return-value]


def _run_deepeval_metrics(
    topic: str,
    actual_output: str,
    retrieval_context: list[str],
) -> list[str]:
    """Run all DeepEval metrics and return a list of errors (empty = all pass)."""
    from deepeval.metrics import (
        AnswerRelevancyMetric,
        FaithfulnessMetric,
        HallucinationMetric,
    )
    from deepeval.test_case import LLMTestCase

    errors: list[str] = []

    # Build test cases — Hallucination uses `context`, others use `retrieval_context`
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

    metrics: list[tuple[str, object, object]] = [
        ("AnswerRelevancy (>= 0.7)", AnswerRelevancyMetric(threshold=0.7), relevancy_case),
        ("Faithfulness    (>= 0.8)", FaithfulnessMetric(threshold=0.8), faithfulness_case),
        ("Hallucination   (<= 0.3)", HallucinationMetric(threshold=0.3), hallucination_case),
    ]

    for name, metric, test_case in metrics:
        try:
            metric.measure(test_case)  # type: ignore[union-attr]
            passed = metric.is_successful()  # type: ignore[union-attr]
            score = metric.score  # type: ignore[union-attr]
            status = "PASS" if passed else "FAIL"
            print(f"  [{status}] {name}  score={score:.2f}")  # noqa: T201
            if not passed:
                reason = getattr(metric, "reason", "below threshold")
                print(f"         reason: {reason}")  # noqa: T201
                errors.append(f"{name}: score={score:.2f}")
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
        print("  Examples:")  # noqa: T201
        print("    uv run python scripts/test_deepeval.py bedrock us.anthropic.claude-sonnet-4-20250514-v1:0")  # noqa: T201
        print("    uv run python scripts/test_deepeval.py vertexai gemini-2.0-flash")  # noqa: T201
        return 1

    provider = sys.argv[1]
    model_id = sys.argv[2]
    settings = get_settings()

    _print_header(provider, model_id)

    # ── 1. Check DeepEval API key ─────────────────────────
    print("[1] Checking DeepEval API key ...")  # noqa: T201
    if not settings.deepeval_api_key:
        print("  FAIL — DEEPEVAL_API_KEY not set")  # noqa: T201
        print("  Set it with: export DEEPEVAL_API_KEY=your-key-here")  # noqa: T201
        return 1
    print("  OK — DEEPEVAL_API_KEY is set")  # noqa: T201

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

    # ── 3. Invoke LLM ────────────────────────────────────
    print()  # noqa: T201
    print(f"[3] Invoking {provider} ({model_id}) with analysis prompt ...")  # noqa: T201
    try:
        actual_output = asyncio.run(_invoke_llm(provider, model_id))
    except Exception as exc:
        print(f"  FAIL — LLM invocation failed: {type(exc).__name__}: {exc}")  # noqa: T201
        return 1

    # ── 4. Validate JSON structure ────────────────────────
    print()  # noqa: T201
    print("[4] Validating LLM output structure ...")  # noqa: T201
    data = _validate_json_structure(actual_output)
    if data is None:
        print("  FAIL — Output is not valid JSON")  # noqa: T201
        print(f"  Raw output (first 300 chars): {actual_output[:300]}")  # noqa: T201
        return 1

    summary = data.get("summary", "")
    findings = data.get("key_findings", [])
    confidence = data.get("confidence", 0)
    print(f"  OK — Valid JSON with {len(findings)} findings, confidence={confidence}")  # noqa: T201
    print(f"  Summary: {str(summary)[:120]}...")  # noqa: T201

    # ── 5. Run DeepEval metrics ───────────────────────────
    print()  # noqa: T201
    print("[5] Running DeepEval metrics against LLM output ...")  # noqa: T201
    # Use the summary + key_findings as the "actual_output" for evaluation
    eval_output = f"{summary}\n\nKey findings:\n" + "\n".join(
        f"- {f}" for f in (findings if isinstance(findings, list) else [])
    )

    errors = _run_deepeval_metrics(
        topic=SAMPLE_TOPIC,
        actual_output=eval_output,
        retrieval_context=SAMPLE_RETRIEVAL_CONTEXT,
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
