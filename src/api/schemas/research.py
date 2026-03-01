"""Pydantic schemas for research API endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ResearchRequest(BaseModel):
    """Request body for submitting a research query."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "query": "What are the latest developments in quantum computing?",
                    "user_id": "user-123",
                    "max_iterations": 3,
                    "llm_client_type": "bedrock",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                    "llm_client_model_fallback_id": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
                }
            ]
        }
    )

    query: str = Field(
        min_length=1,
        max_length=5000,
        description="The research query to analyze",
    )
    user_id: str = Field(
        default="anonymous",
        description="User identifier for personalization",
    )
    max_iterations: int = Field(
        default=3,
        ge=1,
        le=5,
        description="Maximum research iterations",
    )
    llm_client_type: Literal["bedrock", "vertexai"] = Field(
        default="bedrock",
        description="LLM provider to use for this research request",
    )
    llm_client_model_id: str = Field(
        min_length=1,
        description=(
            "Model ID to use (e.g. 'anthropic.claude-sonnet-4-20250514-v1:0' for Bedrock,"
            " 'gemini-2.0-flash' for Vertex AI). Use GET /api/v1/models to list available models."
        ),
    )
    llm_client_model_fallback_id: str | None = Field(
        default=None,
        min_length=1,
        description="Optional fallback model ID if the primary model is unavailable.",
    )


class ResearchResponse(BaseModel):
    """Response body for a completed research analysis."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "session_id": "01JEXAMPLE",
                    "summary": "Quantum computing has seen significant advances...",
                    "key_findings": ["Finding 1", "Finding 2"],
                    "temporal_changes": [],
                    "confidence": 0.85,
                    "sources": [],
                    "topic": "quantum computing",
                    "generated_at": "2026-02-28T12:00:00",
                }
            ]
        }
    )

    session_id: str = Field(description="Unique session identifier")
    summary: str = Field(description="Executive summary")
    key_findings: list[str] = Field(default_factory=list, description="Key findings")
    temporal_changes: list[dict[str, Any]] = Field(default_factory=list, description="Temporal changes")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score")
    sources: list[dict[str, Any]] = Field(default_factory=list, description="Sources")
    topic: str = Field(default="", description="Research topic")
    generated_at: datetime | None = Field(default=None, description="Generation timestamp")


class HealthResponse(BaseModel):
    """Response body for health check."""

    status: str = Field(description="Service status")
    version: str = Field(description="Application version")
    environment: str = Field(description="Current environment")


class ErrorResponse(BaseModel):
    """Structured error response."""

    error: str = Field(description="Error message")
    code: str = Field(description="Machine-readable error code")
    detail: dict[str, Any] | None = Field(default=None, description="Additional error context")


class ModelsResponse(BaseModel):
    """Response body for listing available LLM models."""

    models: dict[str, list[str]] = Field(
        description="Available models keyed by provider name",
    )
