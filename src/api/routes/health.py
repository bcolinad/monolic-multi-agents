"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.schemas.research import HealthResponse
from src.config import get_settings

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=200,
    summary="Health check",
    description="Returns service health status, version, and environment.",
    responses={200: {"description": "Service is healthy"}},
)
async def health_check() -> HealthResponse:
    """Return service health status."""
    settings = get_settings()
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        environment=settings.app_env,
    )
