"""Research API endpoints — submit queries and retrieve results."""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import APIRouter, HTTPException
from starlette.requests import Request
from ulid import ULID

from src.agent.graph import build_graph
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.research import ErrorResponse, ResearchRequest, ResearchResponse
from src.config import get_settings
from src.core.exceptions import AgentBaseError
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
async def submit_research(request: Request, body: ResearchRequest) -> ResearchResponse:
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
        user_id=body.user_id,
        query=body.query[:100],
    )
    log.info("research_request_received")

    agent_run_count.add(1, {"endpoint": "/api/v1/research"})
    agent_active_runs.add(1)
    try:
        graph = build_graph()
        initial_state: dict[str, Any] = {
            "query": body.query,
            "user_id": body.user_id,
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

        final_state = await graph.ainvoke(initial_state)

        result = final_state.get("result", {})

        if final_state.get("error"):
            log.warning("research_completed_with_error", error=final_state["error"])

        log.info("research_complete", confidence=result.get("confidence", 0))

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
        raise HTTPException(status_code=500, detail=exc.to_dict()) from exc
    except Exception as exc:
        log.error("research_unexpected_error", error=str(exc))
        agent_error_count.add(1, {"error.code": "INTERNAL_ERROR"})
        raise HTTPException(
            status_code=500,
            detail={"error": "Internal server error", "code": "INTERNAL_ERROR", "detail": None},
        ) from exc
    finally:
        agent_active_runs.add(-1)
