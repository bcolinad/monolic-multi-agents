"""Self-Improvement API endpoints — evaluations, analysis, and proposals."""

from __future__ import annotations

import time
from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.requests import Request

from src.api.auth.dependencies import get_current_user
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.self_improvement import (
    AnalysisReportListResponse,
    AnalysisReportResponse,
    EvaluationListResponse,
    EvaluationResponse,
    GenerateProposalRequest,
    GenerateReportRequest,
    ProposalListResponse,
    ProposalResponse,
    QualityHistoryResponse,
    ReviewProposalRequest,
    TriggerEvaluationRequest,
)
from src.config import get_settings
from src.core.exceptions import SelfImprovementError

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1/self-improvement", tags=["self-improvement"])


# ── Evaluation Endpoints ─────────────────────────────


@router.get(
    "/evaluations",
    response_model=EvaluationListResponse,
    summary="List evaluations",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def list_evaluations(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    user_id: str | None = Query(default=None),
    start_time: str | None = Query(default=None),
    end_time: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> EvaluationListResponse:
    """List evaluation records with optional filters."""
    from src.self_improvement.evaluation.repository import list_evaluations as _list

    items = _list(user_id=user_id, start_time=start_time, end_time=end_time, limit=limit)
    return EvaluationListResponse(
        evaluations=[EvaluationResponse(**item) for item in items],
        count=len(items),
    )


@router.get(
    "/evaluations/{evaluation_id}",
    response_model=EvaluationResponse,
    summary="Get evaluation by ID",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def get_evaluation(
    evaluation_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> EvaluationResponse:
    """Get a single evaluation record."""
    from src.self_improvement.evaluation.repository import get_evaluation_record

    item = get_evaluation_record(evaluation_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    return EvaluationResponse(**item)


@router.post(
    "/evaluations/trigger",
    response_model=EvaluationResponse,
    summary="Trigger evaluation for a session",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def trigger_evaluation(
    body: TriggerEvaluationRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> EvaluationResponse:
    """Manually trigger evaluation for a completed session."""
    from src.self_improvement.evaluation.repository import get_evaluation_by_session

    existing = get_evaluation_by_session(body.session_id)
    if existing:
        return EvaluationResponse(**existing)

    raise HTTPException(
        status_code=400,
        detail="Manual evaluation trigger requires a completed session with stored state. "
        "Use the automatic evaluation pipeline via research endpoint.",
    )


# ── Analysis Endpoints ───────────────────────────────


@router.post(
    "/analysis/reports",
    response_model=AnalysisReportResponse,
    summary="Generate analysis report",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def generate_report(
    body: GenerateReportRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> AnalysisReportResponse:
    """Generate an on-demand analysis report."""
    try:
        from src.self_improvement.analysis.pattern_detector import generate_analysis_report

        report = await generate_analysis_report(
            prompt_name=body.prompt_name,
            window_hours=body.window_hours,
            report_type="on_demand",
            created_by=user.get("user_id", ""),
        )
        return AnalysisReportResponse(**report)
    except Exception as exc:
        logger.error("analysis_report_generation_failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get(
    "/analysis/reports",
    response_model=AnalysisReportListResponse,
    summary="List analysis reports",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def list_reports(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    prompt_name: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> AnalysisReportListResponse:
    """List analysis reports."""
    from src.self_improvement.analysis.repository import list_analysis_reports

    items = list_analysis_reports(prompt_name=prompt_name, limit=limit)
    return AnalysisReportListResponse(
        reports=[AnalysisReportResponse(**item) for item in items],
        count=len(items),
    )


@router.get(
    "/analysis/reports/{report_id}",
    response_model=AnalysisReportResponse,
    summary="Get analysis report by ID",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def get_report(
    report_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> AnalysisReportResponse:
    """Get a single analysis report."""
    from src.self_improvement.analysis.repository import get_analysis_report

    item = get_analysis_report(report_id)
    if not item:
        raise HTTPException(status_code=404, detail="Report not found")
    return AnalysisReportResponse(**item)


@router.get(
    "/analysis/quality-history",
    response_model=QualityHistoryResponse,
    summary="Get quality metrics over time",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def get_quality_history(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    prompt_name: str = Query(default="global"),
    hours: int = Query(default=24, ge=1, le=720),
) -> QualityHistoryResponse:
    """Get quality metric history from Redis sorted sets."""
    from src.self_improvement.analysis.quality_tracker import get_quality_history as _get_history

    entries = await _get_history(prompt_name, hours)
    return QualityHistoryResponse(
        prompt_name=prompt_name,
        hours=hours,
        entries=entries,
    )


# ── Proposal Endpoints ───────────────────────────────


@router.post(
    "/proposals",
    response_model=ProposalResponse,
    summary="Generate prompt proposal",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def create_proposal(
    body: GenerateProposalRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> ProposalResponse:
    """Generate a prompt improvement proposal from an analysis report."""
    try:
        from src.self_improvement.prompts.proposal_generator import generate_proposal

        proposal = await generate_proposal(
            report_id=body.report_id,
            prompt_name=body.prompt_name,
            created_by=user.get("user_id", ""),
        )
        return ProposalResponse(**proposal)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SelfImprovementError as exc:
        raise HTTPException(status_code=500, detail=exc.to_dict()) from exc


@router.get(
    "/proposals",
    response_model=ProposalListResponse,
    summary="List proposals",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def list_proposals_endpoint(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    prompt_name: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> ProposalListResponse:
    """List prompt proposals."""
    from src.self_improvement.prompts.repository import list_proposals

    items = list_proposals(prompt_name=prompt_name, review_status=review_status, limit=limit)
    return ProposalListResponse(
        proposals=[ProposalResponse(**item) for item in items],
        count=len(items),
    )


@router.get(
    "/proposals/{proposal_id}",
    response_model=ProposalResponse,
    summary="Get proposal by ID",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def get_proposal_endpoint(
    proposal_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> ProposalResponse:
    """Get a single prompt proposal."""
    from src.self_improvement.prompts.repository import get_proposal

    item = get_proposal(proposal_id)
    if not item:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return ProposalResponse(**item)


@router.post(
    "/proposals/{proposal_id}/review",
    response_model=ProposalResponse,
    summary="Review a proposal",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def review_proposal(
    proposal_id: str,
    body: ReviewProposalRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> ProposalResponse:
    """Submit a human review decision for a proposal."""
    from src.self_improvement.prompts.repository import get_proposal, update_proposal

    proposal = get_proposal(proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")

    if proposal.get("review_status") != "pending":
        raise HTTPException(status_code=400, detail="Proposal has already been reviewed")

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    update_proposal(
        proposal_id,
        {
            "review_status": body.decision,
            "reviewed_by": user.get("user_id", ""),
            "reviewed_at": now,
            "review_notes": body.notes,
        },
    )

    updated = get_proposal(proposal_id)
    if not updated:
        raise HTTPException(status_code=500, detail="Failed to retrieve updated proposal")
    return ProposalResponse(**updated)


@router.post(
    "/proposals/{proposal_id}/revalidate-safety",
    response_model=ProposalResponse,
    summary="Re-run safety validation",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_self_improvement}/minute")
async def revalidate_safety(
    proposal_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> ProposalResponse:
    """Re-run safety validation on a proposal."""
    try:
        from src.self_improvement.prompts.safety_validator import validate_proposal_safety

        result = await validate_proposal_safety(proposal_id)
        return ProposalResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
