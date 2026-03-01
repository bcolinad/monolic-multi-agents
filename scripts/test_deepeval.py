"""Standalone diagnostic script for DeepEval integration.

Validates that DeepEval is properly installed, the API key is configured,
and basic metrics can run against sample data.

Usage:
    uv run python scripts/test_deepeval.py

Exit codes:
    0 — all checks passed
    1 — one or more checks failed
"""

from __future__ import annotations

import os
import sys


def main() -> int:
    """Run DeepEval diagnostic checks."""
    errors: list[str] = []

    # Check 1: API key
    api_key = os.environ.get("DEEPEVAL_API_KEY", "")
    if not api_key:
        print("[FAIL] DEEPEVAL_API_KEY not set in environment")  # noqa: T201
        print("  Set it with: export DEEPEVAL_API_KEY=your-key-here")  # noqa: T201
        return 1
    print("[PASS] DEEPEVAL_API_KEY is set")  # noqa: T201

    # Check 2: Import deepeval
    try:
        from deepeval.metrics import (  # noqa: F401
            AnswerRelevancyMetric,
            FaithfulnessMetric,
            HallucinationMetric,
        )
        from deepeval.test_case import LLMTestCase  # noqa: F401

        print("[PASS] deepeval imported successfully")  # noqa: T201
    except ImportError as exc:
        print(f"[FAIL] Cannot import deepeval: {exc}")  # noqa: T201
        print("  Install with: uv sync --group dev")  # noqa: T201
        return 1

    # Check 3: Create test case
    from deepeval.metrics import (
        AnswerRelevancyMetric,
        FaithfulnessMetric,
        HallucinationMetric,
    )
    from deepeval.test_case import LLMTestCase

    test_case = LLMTestCase(
        input="What is quantum computing?",
        actual_output=(
            "Quantum computing uses quantum mechanical phenomena like "
            "superposition and entanglement to process information."
        ),
        retrieval_context=[
            "Quantum computing is a type of computation that harnesses "
            "quantum mechanical phenomena such as superposition and entanglement."
        ],
        context=[
            "Quantum computing is a type of computation that harnesses "
            "quantum mechanical phenomena such as superposition and entanglement."
        ],
    )
    print("[PASS] LLMTestCase created")  # noqa: T201

    # Check 4: Run metrics
    metrics = [
        ("AnswerRelevancy", AnswerRelevancyMetric(threshold=0.7)),
        ("Faithfulness", FaithfulnessMetric(threshold=0.8)),
        ("Hallucination", HallucinationMetric(threshold=0.3)),
    ]

    for name, metric in metrics:
        try:
            metric.measure(test_case)
            status = "PASS" if metric.is_successful() else "WARN"
            print(f"[{status}] {name}: score={metric.score:.2f}, passed={metric.is_successful()}")  # noqa: T201
            if not metric.is_successful():
                errors.append(f"{name} did not meet threshold")
        except Exception as exc:
            print(f"[FAIL] {name}: {exc}")  # noqa: T201
            errors.append(f"{name} raised: {exc}")

    if errors:
        print(f"\n{len(errors)} issue(s) found:")  # noqa: T201
        for err in errors:
            print(f"  - {err}")  # noqa: T201
        return 1

    print("\nAll DeepEval checks passed!")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
