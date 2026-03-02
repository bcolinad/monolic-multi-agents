"""Evaluate agent runs using DeepEval metrics and persist results."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import structlog
from ulid import ULID

from src.config import Settings
from src.observability.otel_metrics import (
    self_improvement_evaluation_count,
    self_improvement_evaluation_duration,
)
from src.self_improvement.evaluation.repository import put_evaluation_record

logger = structlog.get_logger(__name__)


def _build_judge_model(provider: str, model_id: str, settings: Settings) -> Any:
    """Build a DeepEval native judge model for evaluation."""
    if provider == "bedrock":
        from deepeval.models import AmazonBedrockModel

        return AmazonBedrockModel(
            model_id=model_id,
            region_name=settings.aws_region,
            generation_kwargs={"temperature": 0, "topP": 0.9},
        )

    if provider == "vertexai":
        from deepeval.models import GeminiModel

        return GeminiModel(
            model_name=model_id,
            project=settings.google_project,
            location=settings.google_location,
            temperature=0,
        )

    raise ValueError(f"Unsupported provider for judge model: {provider}")


def _run_metrics_sync(
    query: str,
    actual_output: str,
    retrieval_context: list[str],
    judge_model: Any,
    settings: Settings,
) -> dict[str, Any]:
    """Run DeepEval metrics synchronously (called via asyncio.to_thread)."""
    from deepeval import evaluate
    from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric, HallucinationMetric
    from deepeval.test_case import LLMTestCase

    test_case = LLMTestCase(
        input=query,
        actual_output=actual_output,
        retrieval_context=retrieval_context,
    )

    relevancy = AnswerRelevancyMetric(
        threshold=settings.eval_relevancy_threshold,
        model=judge_model,
    )
    faithfulness = FaithfulnessMetric(
        threshold=settings.eval_faithfulness_threshold,
        model=judge_model,
    )
    hallucination = HallucinationMetric(
        threshold=settings.eval_hallucination_threshold,
        model=judge_model,
    )

    results: dict[str, Any] = {
        "relevancy_score": 0.0,
        "faithfulness_score": 0.0,
        "hallucination_score": 0.0,
        "relevancy_passed": False,
        "faithfulness_passed": False,
        "hallucination_passed": False,
    }

    metrics = [
        ("relevancy", relevancy),
        ("faithfulness", faithfulness),
        ("hallucination", hallucination),
    ]

    for i, (name, metric) in enumerate(metrics):
        if i > 0:
            time.sleep(5)
        try:
            evaluate(  # type: ignore[operator]
                test_cases=[test_case],
                metrics=[metric],
                run_async=False,
            )
            results[f"{name}_score"] = metric.score if metric.score is not None else 0.0
            results[f"{name}_passed"] = metric.is_successful()
        except Exception as exc:
            logger.warning(f"metric_{name}_failed", error=str(exc))

    return results


async def evaluate_run(
    *,
    session_id: str,
    user_id: str,
    query: str,
    topic: str,
    model_id: str,
    provider: str,
    final_state: dict[str, Any],
    settings: Settings,
    intent: str = "",
    routed_agents: list[str] | None = None,
) -> dict[str, Any]:
    """Evaluate a completed agent run and persist the results.

    Runs DeepEval metrics in a thread pool (sync internally), then saves
    the evaluation record to DynamoDB and optionally posts LangSmith feedback.

    Returns:
        The evaluation record dict.
    """
    evaluation_id = str(ULID())
    start = time.monotonic()
    log = logger.bind(evaluation_id=evaluation_id, session_id=session_id)
    log.info("evaluation_started")

    result = final_state.get("result", {})
    actual_output = result.get("summary", "")
    retrieval_context = [
        ctx.get("content", "") if isinstance(ctx, dict) else str(ctx)
        for ctx in final_state.get("retrieved_context", [])
    ]

    scores: dict[str, Any] = {
        "relevancy_score": 0.0,
        "faithfulness_score": 0.0,
        "hallucination_score": 0.0,
        "relevancy_passed": False,
        "faithfulness_passed": False,
        "hallucination_passed": False,
    }
    eval_error: str | None = None

    try:
        judge_model = _build_judge_model(provider, model_id, settings)
        scores = await asyncio.to_thread(
            _run_metrics_sync,
            query,
            actual_output,
            retrieval_context,
            judge_model,
            settings,
        )
    except Exception as exc:
        eval_error = str(exc)
        log.error("evaluation_metrics_failed", error=eval_error)

    duration = time.monotonic() - start
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    import json as _json

    record: dict[str, Any] = {
        "evaluation_id": evaluation_id,
        "session_id": session_id,
        "user_id": user_id,
        "query": query[:500],
        "topic": topic,
        "model_id": model_id,
        "provider": provider,
        "intent": intent,
        "routed_agents": _json.dumps(routed_agents or []),
        "relevancy_score": str(scores["relevancy_score"]),
        "faithfulness_score": str(scores["faithfulness_score"]),
        "hallucination_score": str(scores["hallucination_score"]),
        "confidence_score": str(result.get("confidence", 0.0)),
        "relevancy_passed": scores["relevancy_passed"],
        "faithfulness_passed": scores["faithfulness_passed"],
        "hallucination_passed": scores["hallucination_passed"],
        "input_tokens": 0,
        "output_tokens": 0,
        "latency_ms": int(duration * 1000),
        "iteration_count": final_state.get("iteration", 0),
        "error": eval_error or final_state.get("error"),
        "langsmith_run_id": None,
        "created_at": now,
        "evaluated_at": now,
    }

    put_evaluation_record(record)

    # Post LangSmith feedback if tracing is enabled
    if settings.langsmith_tracing and settings.langsmith_api_key:
        try:
            from src.self_improvement.evaluation.langsmith_feedback import (
                post_feedback_to_langsmith,
            )

            await asyncio.to_thread(
                post_feedback_to_langsmith,
                session_id=session_id,
                scores=scores,
                settings=settings,
            )
        except Exception as exc:
            log.warning("langsmith_feedback_failed", error=str(exc))

    self_improvement_evaluation_count.add(1, {"provider": provider})
    self_improvement_evaluation_duration.record(duration, {"provider": provider})

    log.info(
        "evaluation_completed",
        relevancy=scores["relevancy_score"],
        faithfulness=scores["faithfulness_score"],
        hallucination=scores["hallucination_score"],
        duration_s=round(duration, 2),
    )

    return record
