#!/usr/bin/env python3
"""Standalone diagnostic script for DeepEval integration.

Invokes a real LLM provider (Bedrock or Vertex AI) via the agent's analysis
prompt, then evaluates the output with DeepEval metrics — using the SAME
provider as the judge (no OpenAI key required).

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
    print(f"  Provider  : {provider}")  # noqa: T201
    print(f"  Model     : {model_id}")  # noqa: T201
    print("  Judge     : same provider (no OpenAI key needed)")  # noqa: T201
    print(f"  Topic     : {SAMPLE_TOPIC[:50]}...")  # noqa: T201
    print(f"  DeepEval  : {'configured' if settings.deepeval_api_key else 'NOT configured'}")  # noqa: T201
    print()  # noqa: T201


def _build_judge_model(provider: str, model_id: str) -> object:
    """Build a DeepEval judge model that uses Bedrock or Vertex AI.

    DeepEval defaults to OpenAI for judging. We wrap our existing LangChain
    LLM so the same provider evaluates the output — no OpenAI key needed.
    """
    from deepeval.models.base_model import DeepEvalBaseLLM

    from src.integrations.llm import get_llm_for_provider

    class LangChainJudge(DeepEvalBaseLLM):
        """Wrap a LangChain BaseChatModel for DeepEval judging."""

        def __init__(self, llm_provider: str, llm_model_id: str) -> None:
            self._provider = llm_provider
            self._model_id = llm_model_id
            self._llm = get_llm_for_provider(llm_provider, llm_model_id)

        def load_model(self) -> object:
            return self._llm

        def generate(self, prompt: str) -> str:
            response = self._llm.invoke(prompt)
            return response.content if isinstance(response.content, str) else str(response.content)

        async def a_generate(self, prompt: str) -> str:
            response = await self._llm.ainvoke(prompt)
            return response.content if isinstance(response.content, str) else str(response.content)

        def get_model_name(self) -> str:
            return f"{self._provider}/{self._model_id}"

    return LangChainJudge(provider, model_id)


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
    judge_model: object,
) -> list[str]:
    """Run all DeepEval metrics using the same provider as judge."""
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

    # Pass judge_model to each metric so it uses Bedrock/VertexAI, not OpenAI
    metrics: list[tuple[str, object, object]] = [
        ("AnswerRelevancy (>= 0.7)", AnswerRelevancyMetric(threshold=0.7, model=judge_model), relevancy_case),
        ("Faithfulness    (>= 0.8)", FaithfulnessMetric(threshold=0.8, model=judge_model), faithfulness_case),
        ("Hallucination   (<= 0.3)", HallucinationMetric(threshold=0.3, model=judge_model), hallucination_case),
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
        print("  Judge: uses the SAME provider (no OpenAI key needed)")  # noqa: T201
        print()  # noqa: T201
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
        print("  WARN — DEEPEVAL_API_KEY not set (dashboard logging disabled)")  # noqa: T201
        print("  Metrics will still run locally using your provider as judge")  # noqa: T201
    else:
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
        from deepeval.models.base_model import DeepEvalBaseLLM  # noqa: F401
        from deepeval.test_case import LLMTestCase  # noqa: F401

        print("  OK — deepeval imported successfully")  # noqa: T201
    except ImportError as exc:
        print(f"  FAIL — Cannot import deepeval: {exc}")  # noqa: T201
        print("  Install with: uv sync --group dev")  # noqa: T201
        return 1

    # ── 3. Build judge model ──────────────────────────────
    print()  # noqa: T201
    print(f"[3] Building judge model from {provider}/{model_id} ...")  # noqa: T201
    try:
        judge_model = _build_judge_model(provider, model_id)
        print(f"  OK — Judge model: {judge_model.get_model_name()}")  # type: ignore[union-attr]  # noqa: T201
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
    print(f"  OK — Valid JSON with {len(findings)} findings, confidence={confidence}")  # noqa: T201
    print(f"  Summary: {str(summary)[:120]}...")  # noqa: T201

    # ── 6. Run DeepEval metrics ───────────────────────────
    print()  # noqa: T201
    print(f"[6] Running DeepEval metrics (judge: {provider}/{model_id}) ...")  # noqa: T201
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
