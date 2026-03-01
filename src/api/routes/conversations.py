"""Conversation history API endpoints — list, view, and delete past sessions."""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.requests import Request

from src.api.auth.dependencies import get_current_user
from src.api.conversations.repository import (
    delete_conversation,
    get_conversation,
    list_user_conversations,
)
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.conversations import (
    ConversationCostSummary,
    ConversationDeleteResponse,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummary,
    ResearchResult,
)
from src.config import get_settings
from src.integrations.cost_tracker import get_session_cost

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


@router.get(
    "",
    response_model=ConversationListResponse,
    summary="List conversations",
    description="List the authenticated user's past research sessions, newest first.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def list_conversations(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=200),
    start_time: str | None = Query(default=None, description="Lower bound (Unix timestamp)"),
    end_time: str | None = Query(default=None, description="Upper bound (Unix timestamp)"),
) -> ConversationListResponse:
    """Return paginated conversations for the authenticated user."""
    items = list_user_conversations(
        user["user_id"],
        limit=limit,
        start_time=start_time,
        end_time=end_time,
    )
    return ConversationListResponse(
        conversations=[ConversationSummary(**item) for item in items],
        count=len(items),
    )


@router.get(
    "/{session_id}",
    response_model=ConversationDetailResponse,
    summary="Get conversation detail",
    description="Retrieve full details of a specific conversation. Ownership is enforced.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def get_conversation_detail(
    session_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> ConversationDetailResponse:
    """Return details of a specific conversation, enforcing ownership."""
    item = get_conversation(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if item["user_id"] != user["user_id"]:
        raise HTTPException(status_code=403, detail="Not authorized to view this conversation")

    # Build research result from stored data (pop to avoid duplicate kwarg)
    raw_result = item.pop("result", None)
    research_result = ResearchResult(**raw_result) if raw_result else None

    # Fetch cost data from conversation_costs table
    cost_item = get_session_cost(session_id)
    cost_summary = (
        ConversationCostSummary(
            input_tokens=int(cost_item.get("input_tokens", 0)),
            output_tokens=int(cost_item.get("output_tokens", 0)),
            total_cost=float(cost_item.get("total_cost", 0)),
            invocation_count=int(cost_item.get("invocation_count", 0)),
            model_id=cost_item.get("model_id", ""),
        )
        if cost_item
        else None
    )

    return ConversationDetailResponse(**item, result=research_result, cost=cost_summary)


@router.delete(
    "/{session_id}",
    response_model=ConversationDeleteResponse,
    summary="Delete conversation",
    description="Soft-delete a conversation. Ownership is enforced.",
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_research}/minute")
async def delete_conversation_endpoint(
    session_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> ConversationDeleteResponse:
    """Soft-delete a conversation, enforcing ownership."""
    item = get_conversation(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if item["user_id"] != user["user_id"]:
        raise HTTPException(status_code=403, detail="Not authorized to delete this conversation")

    delete_conversation(session_id)

    return ConversationDeleteResponse(
        message="Conversation deleted successfully",
        session_id=session_id,
    )
