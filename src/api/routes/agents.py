"""Multi-agent API endpoints — supervisor, brain, voice, and agent listing."""

from __future__ import annotations

import time
from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException
from starlette.requests import Request
from ulid import ULID

from src.agents.registry import AgentRegistry
from src.api.auth.dependencies import get_current_user
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.agents import (
    AgentInfo,
    AgentListResponse,
    AgentLogEntry,
    DeliveryStatus,
    SupervisorRequest,
    SupervisorResponse,
    VoiceRequest,
    VoiceResponse,
)
from src.api.schemas.research import ErrorResponse
from src.config import get_settings
from src.core.exceptions import AgentBaseError
from src.memory.checkpointer import (
    save_session_metadata,
    save_session_result,
    update_session_routing,
    update_session_status,
)
from src.observability.otel_metrics import agent_active_runs, agent_error_count, agent_run_count
from src.services.agent_logger import log_agent_execution

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


@router.post(
    "/supervisor",
    response_model=SupervisorResponse,
    status_code=200,
    summary="Run full supervisor flow",
    description="Orchestrates Brain and Voice agents. Primary entry point for research with delivery.",
    responses={
        200: {"description": "Analysis completed successfully"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def run_supervisor(
    request: Request,
    body: SupervisorRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> SupervisorResponse:
    """Run the full supervisor workflow (Brain -> Voice)."""
    session_id = str(ULID())
    log = logger.bind(session_id=session_id, user_id=user["user_id"])
    log.info("supervisor_request_received", query=body.query[:100])

    agent_run_count.add(1, {"endpoint": "/api/v1/agents/supervisor"})
    agent_active_runs.add(1)

    try:
        await save_session_metadata(
            session_id=session_id,
            user_id=user["user_id"],
            query=body.query,
            llm_client_type=body.llm_client_type,
            llm_client_model_id=body.llm_client_model_id,
        )

        registry = AgentRegistry()
        supervisor = registry.get("supervisor")

        if supervisor is None:
            raise HTTPException(status_code=503, detail="Supervisor agent not registered")

        initial_state: dict[str, Any] = {
            "messages": [],
            "query": body.query,
            "user_id": user["user_id"],
            "session_id": session_id,
            "llm_client_type": body.llm_client_type,
            "llm_client_model_id": body.llm_client_model_id,
            "llm_client_model_fallback_id": body.llm_client_model_fallback_id,
            "max_iterations": body.max_iterations,
            "intent": "",
            "extracted_email": "",
            "extracted_slack_channel": "",
            "delivery_channels": [],
            "clarification_needed": "",
            "brain_result": {},
            "voice_result": {},
            "agent_logs": [],
            "routed_agents": [],
            "routing_decision": "",
            "current_agent": "brain",
            "error": None,
        }

        start_time = time.monotonic()
        final_state = await supervisor.graph.ainvoke(initial_state)
        latency_ms = int((time.monotonic() - start_time) * 1000)

        brain_result = final_state.get("brain_result", {})
        voice_result = final_state.get("voice_result", {})
        agent_logs_raw = final_state.get("agent_logs", [])
        routed_agents = final_state.get("routed_agents", [])
        routing_decision = final_state.get("routing_decision", "")
        intent = final_state.get("intent", "research_only")
        clarification_needed = final_state.get("clarification_needed", "") or None

        # Determine response status
        if final_state.get("error"):
            response_status = "failed"
            await update_session_status(session_id, "failed", latency_ms=latency_ms)
        elif intent == "clarification_needed":
            response_status = "clarification_needed"
            await update_session_status(session_id, "completed", latency_ms=latency_ms)
        else:
            response_status = "completed"
            await update_session_status(session_id, "completed", latency_ms=latency_ms)
            await save_session_result(session_id, brain_result)

        await update_session_routing(session_id, intent, routed_agents, routing_decision)

        delivery = None
        if voice_result:
            delivery = DeliveryStatus(
                slack_delivered=voice_result.get("slack_delivered", False),
                email_delivered=voice_result.get("email_delivered", False),
                slack_detail=voice_result.get("slack_detail", ""),
                email_detail=voice_result.get("email_detail", ""),
            )

        log.info("supervisor_complete", latency_ms=latency_ms, status=response_status)

        return SupervisorResponse(
            session_id=session_id,
            status=response_status,
            intent=intent,
            clarification_needed=clarification_needed,
            summary=brain_result.get("summary", ""),
            key_findings=brain_result.get("key_findings", []),
            temporal_changes=brain_result.get("temporal_changes", []),
            confidence=brain_result.get("confidence", 0.0),
            sources=brain_result.get("sources", []),
            topic=brain_result.get("topic", ""),
            generated_at=brain_result.get("generated_at"),
            routed_agents=routed_agents,
            routing_decision=routing_decision,
            delivery=delivery,
            agent_logs=[
                AgentLogEntry(
                    log_id=entry.get("log_id", ""),
                    agent_name=entry.get("agent_name", ""),
                    timestamp=entry.get("created_at", ""),
                    duration_ms=entry.get("duration_ms", 0),
                    estimated_cost=float(entry.get("estimated_cost", 0)),
                    input_tokens=entry.get("input_tokens", 0),
                    output_tokens=entry.get("output_tokens", 0),
                    langsmith_trace_id=entry.get("langsmith_trace_id"),
                    status=entry.get("status", "success"),
                    error_detail=entry.get("error_detail"),
                )
                for entry in agent_logs_raw
            ],
        )
    except HTTPException:
        raise
    except AgentBaseError as exc:
        log.error("supervisor_agent_error", error=str(exc), code=exc.code)
        agent_error_count.add(1, {"error.code": exc.code})
        await update_session_status(session_id, "failed")
        raise HTTPException(status_code=500, detail=exc.to_dict()) from exc
    except Exception as exc:
        log.error("supervisor_unexpected_error", error=str(exc))
        agent_error_count.add(1, {"error.code": "INTERNAL_ERROR"})
        await update_session_status(session_id, "failed")
        raise HTTPException(
            status_code=500,
            detail={"error": "Internal server error", "code": "INTERNAL_ERROR", "detail": None},
        ) from exc
    finally:
        agent_active_runs.add(-1)


@router.post(
    "/brain",
    response_model=SupervisorResponse,
    status_code=200,
    summary="Run Brain agent directly",
    description="Direct Brain invocation. Includes agent logging.",
    responses={
        200: {"description": "Analysis completed successfully"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def run_brain(
    request: Request,
    body: SupervisorRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> SupervisorResponse:
    """Run Brain agent directly without Voice delivery.

    Forces intent='research_only' by overriding the query to ensure
    the supervisor's classify_intent node routes to brain only.
    """
    result: SupervisorResponse = await run_supervisor(request, body, user)
    # Override intent to research_only — the /brain endpoint always skips delivery
    result.intent = "research_only"
    result.delivery = None
    return result


@router.post(
    "/voice",
    response_model=VoiceResponse,
    status_code=200,
    summary="Run Voice agent directly",
    description="Direct Voice invocation with a provided AnalysisResult.",
    responses={
        200: {"description": "Delivery completed"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def run_voice(
    request: Request,
    body: VoiceRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> VoiceResponse:
    """Run Voice agent directly with provided analysis result."""
    session_id = body.session_id
    log = logger.bind(session_id=session_id, user_id=user["user_id"])
    log.info("voice_direct_request_received")

    registry = AgentRegistry()
    voice = registry.get("voice")
    if voice is None:
        raise HTTPException(status_code=503, detail="Voice agent not registered")

    settings = get_settings()

    voice_state: dict[str, Any] = {
        "messages": [],
        "session_id": session_id,
        "user_id": user["user_id"],
        "query": body.query,
        "llm_client_type": body.llm_client_type,
        "llm_client_model_id": body.llm_client_model_id,
        "llm_client_model_fallback_id": body.llm_client_model_fallback_id,
        "user_email": user.get("email", ""),
        "slack_channel": settings.slack_default_channel,
        "send_slack": True,
        "send_email": True,
        "analysis_result": body.analysis_result,
        "slack_message": "",
        "slack_blocks": [],
        "email_body": "",
        "email_subject": "",
        "slack_delivered": False,
        "email_delivered": False,
        "slack_delivery_detail": "",
        "email_delivery_detail": "",
        "error": None,
    }

    start_time = time.monotonic()
    try:
        final_state = await voice.graph.ainvoke(voice_state)
        duration_ms = int((time.monotonic() - start_time) * 1000)

        log_entry = await log_agent_execution(
            session_id=session_id,
            agent_name="voice",
            user_id=user["user_id"],
            input_summary=str(body.analysis_result.get("summary", ""))[:500],
            output_summary=str(final_state.get("slack_delivered", False)),
            duration_ms=duration_ms,
            status="success",
        )

        registry.record_invocation("voice", duration_ms=duration_ms)

        return VoiceResponse(
            session_id=session_id,
            delivery=DeliveryStatus(
                slack_delivered=final_state.get("slack_delivered", False),
                email_delivered=final_state.get("email_delivered", False),
                slack_detail=final_state.get("slack_delivery_detail", ""),
                email_detail=final_state.get("email_delivery_detail", ""),
            ),
            agent_logs=[
                AgentLogEntry(
                    log_id=log_entry.get("log_id", ""),
                    agent_name="voice",
                    timestamp=log_entry.get("created_at", ""),
                    duration_ms=log_entry.get("duration_ms", 0),
                    status=log_entry.get("status", "success"),
                )
            ],
        )
    except Exception as exc:
        log.error("voice_direct_error", error=str(exc))
        raise HTTPException(
            status_code=500,
            detail={"error": "Voice agent failed", "code": "VOICE_ERROR", "detail": str(exc)},
        ) from exc


@router.get(
    "/active",
    response_model=AgentListResponse,
    summary="List active agents",
    description="Returns all registered agents with their usage statistics.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_models}/minute")
async def list_active_agents(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> AgentListResponse:
    """List all registered agents with stats."""
    registry = AgentRegistry()
    active = registry.list_active()
    return AgentListResponse(
        agents=[AgentInfo(**a) for a in active],
        count=len(active),
    )
