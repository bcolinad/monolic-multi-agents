"""Cost history API endpoints — list, summarize, and view session costs."""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.requests import Request

from src.api.auth.dependencies import get_current_user
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.costs import (
    CostListResponse,
    CostRecord,
    CostSummaryResponse,
)
from src.config import get_settings
from src.integrations.cost_tracker import (
    get_session_cost,
    get_user_cost_summary,
    list_user_costs,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1/costs", tags=["costs"])


@router.get(
    "",
    response_model=CostListResponse,
    summary="List cost records",
    description="List the authenticated user's cost records, newest first.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def list_costs(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=200),
    start_time: str | None = Query(default=None, description="Lower bound (Unix timestamp)"),
    end_time: str | None = Query(default=None, description="Upper bound (Unix timestamp)"),
) -> CostListResponse:
    """Return paginated cost records for the authenticated user."""
    items = list_user_costs(
        user["user_id"],
        limit=limit,
        start_time=start_time,
        end_time=end_time,
    )
    return CostListResponse(
        costs=[CostRecord(**item) for item in items],
        count=len(items),
    )


@router.get(
    "/summary",
    response_model=CostSummaryResponse,
    summary="Get cost summary",
    description="Aggregated cost summary with per-model breakdown for the authenticated user.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def get_cost_summary(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    start_time: str | None = Query(default=None, description="Lower bound (Unix timestamp)"),
    end_time: str | None = Query(default=None, description="Upper bound (Unix timestamp)"),
) -> CostSummaryResponse:
    """Return aggregated cost summary for the authenticated user."""
    summary = get_user_cost_summary(
        user["user_id"],
        start_time=start_time,
        end_time=end_time,
    )
    return CostSummaryResponse(**summary)


@router.get(
    "/{session_id}",
    response_model=CostRecord,
    summary="Get session cost",
    description="Retrieve cost data for a specific session. Ownership is enforced.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def get_session_cost_endpoint(
    session_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> CostRecord:
    """Return cost data for a specific session, enforcing ownership."""
    item = get_session_cost(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="Cost record not found")

    if item["user_id"] != user["user_id"]:
        raise HTTPException(status_code=403, detail="Not authorized to view this cost record")

    return CostRecord(**item)
