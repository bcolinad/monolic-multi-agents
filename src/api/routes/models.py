"""Models API endpoint — list available LLM models per provider.

Makes real API calls to AWS Bedrock and Google Vertex AI, so the endpoint
requires valid cloud credentials.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from starlette.requests import Request

from src.api.auth.dependencies import get_current_user
from src.api.middleware.rate_limiter import limiter
from src.api.schemas.research import ErrorResponse, ModelsResponse
from src.config import get_settings
from src.core.exceptions import LLMProviderError
from src.integrations.llm import list_available_models

router = APIRouter(prefix="/api/v1", tags=["models"])


@router.get(
    "/models",
    response_model=ModelsResponse,
    status_code=200,
    summary="List available LLM models",
    description="Queries cloud providers for available models. Requires valid AWS and/or Google credentials.",
    responses={
        200: {"description": "Available models returned successfully"},
        400: {"model": ErrorResponse, "description": "Invalid provider"},
        500: {"model": ErrorResponse, "description": "Cloud API call failed"},
    },
)
@limiter.limit(lambda: f"{get_settings().api_rate_limit_models}/minute")
async def get_models(
    request: Request, llm_client_type: str | None = None, user: dict[str, Any] = Depends(get_current_user)
) -> ModelsResponse:
    """List available LLM models by querying cloud provider APIs.

    Args:
        llm_client_type: Optional provider filter ("bedrock" or "vertexai").

    Returns:
        Models grouped by provider.
    """
    try:
        models = await asyncio.to_thread(list_available_models, llm_client_type)
    except LLMProviderError as exc:
        status = 400 if exc.code == "UNSUPPORTED_LLM_PROVIDER" else 500
        raise HTTPException(status_code=status, detail=exc.to_dict()) from exc

    return ModelsResponse(models=models)
