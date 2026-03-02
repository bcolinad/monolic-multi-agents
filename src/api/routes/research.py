"""Research API endpoints — submit queries and retrieve results."""

from __future__ import annotations

import asyncio
import random
import time
from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException
from starlette.requests import Request
from ulid import ULID

from src.agents.brain.graph import build_brain_graph
from src.api.auth.dependencies import get_current_user
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.research import ErrorResponse, ResearchRequest, ResearchResponse
from src.config import Settings, get_settings
from src.core.exceptions import AgentBaseError
from src.integrations.cost_tracker import update_session_latency
from src.memory.checkpointer import save_session_metadata, save_session_result, update_session_status
from src.observability.otel_metrics import agent_active_runs, agent_error_count, agent_run_count

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["research"])


@router.post(
    "/research",
    response_model=ResearchResponse,
    status_code=200,
    summary="Submit a research query",
    description="Submit a research topic for the agent to analyze. Returns structured analysis results.",
    responses={
        200: {"description": "Analysis completed successfully"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def submit_research(
    request: Request, body: ResearchRequest, user: dict[str, Any] = Depends(get_current_user)
) -> ResearchResponse:
    """Submit a research query and return the analysis result.

    Args:
        request: The incoming HTTP request (required by slowapi).
        body: The research query and parameters.

    Returns:
        Structured analysis result.
    """
    session_id = str(ULID())
    log = logger.bind(
        session_id=session_id,
        user_id=user["user_id"],
        query=body.query[:100],
    )
    log.info("research_request_received")

    agent_run_count.add(1, {"endpoint": "/api/v1/research"})
    agent_active_runs.add(1)
    try:
        await save_session_metadata(
            session_id=session_id,
            user_id=user["user_id"],
            query=body.query,
            llm_client_type=body.llm_client_type,
            llm_client_model_id=body.llm_client_model_id,
        )

        graph = build_brain_graph()
        initial_state: dict[str, Any] = {
            "query": body.query,
            "user_id": user["user_id"],
            "session_id": session_id,
            "llm_client_type": body.llm_client_type,
            "llm_client_model_id": body.llm_client_model_id,
            "llm_client_model_fallback_id": body.llm_client_model_fallback_id,
            "messages": [],
            "topic": "",
            "retrieved_context": [],
            "temporal_facts": [],
            "user_context": {},
            "research_plan": {},
            "analysis": "",
            "analysis_feedback": "",
            "result": {},
            "error": None,
            "needs_more_info": False,
            "iteration": 0,
            "max_iterations": body.max_iterations,
        }

        start_time = time.monotonic()
        final_state = await graph.ainvoke(initial_state)
        latency_ms = int((time.monotonic() - start_time) * 1000)

        result = final_state.get("result", {})

        if final_state.get("error"):
            log.warning("research_completed_with_error", error=final_state["error"])
            await update_session_status(session_id, "failed", latency_ms=latency_ms)
        else:
            await update_session_status(session_id, "completed", latency_ms=latency_ms)
            await save_session_result(session_id, result)

        update_session_latency(session_id, latency_ms)

        log.info("research_complete", confidence=result.get("confidence", 0), latency_ms=latency_ms)

        # Fire-and-forget background evaluation
        settings = get_settings()
        if (
            settings.self_improvement_enabled and random.random() < settings.self_improvement_eval_sample_rate  # noqa: S311
        ):
            background_tasks: set[asyncio.Task[None]] = set()
            task = asyncio.create_task(
                _evaluate_run_background(session_id, user["user_id"], body, final_state, settings)
            )
            background_tasks.add(task)
            task.add_done_callback(background_tasks.discard)

        return ResearchResponse(
            session_id=session_id,
            summary=result.get("summary", ""),
            key_findings=result.get("key_findings", []),
            temporal_changes=result.get("temporal_changes", []),
            confidence=result.get("confidence", 0.0),
            sources=result.get("sources", []),
            topic=result.get("topic", ""),
            generated_at=result.get("generated_at"),
        )
    except AgentBaseError as exc:
        log.error("research_agent_error", error=str(exc), code=exc.code)
        agent_error_count.add(1, {"error.code": exc.code})
        await update_session_status(session_id, "failed")
        raise HTTPException(status_code=500, detail=exc.to_dict()) from exc
    except Exception as exc:
        log.error("research_unexpected_error", error=str(exc))
        agent_error_count.add(1, {"error.code": "INTERNAL_ERROR"})
        await update_session_status(session_id, "failed")
        raise HTTPException(
            status_code=500,
            detail={"error": "Internal server error", "code": "INTERNAL_ERROR", "detail": None},
        ) from exc
    finally:
        agent_active_runs.add(-1)


async def _evaluate_run_background(
    session_id: str,
    user_id: str,
    body: ResearchRequest,
    final_state: dict[str, Any],
    settings: Settings,
) -> None:
    """Run evaluation in the background — never propagate exceptions."""
    try:
        from src.self_improvement.evaluation.evaluator import evaluate_run

        await evaluate_run(
            session_id=session_id,
            user_id=user_id,
            query=body.query,
            topic=final_state.get("topic", ""),
            model_id=body.llm_client_model_id,
            provider=body.llm_client_type,
            final_state=final_state,
            settings=settings,
        )
    except Exception as exc:
        logger.warning("background_evaluation_failed", session_id=session_id, error=str(exc))
