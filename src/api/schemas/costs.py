"""Pydantic schemas for cost history endpoints."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CostRecord(BaseModel):
    """Single session cost record."""

    model_config = ConfigDict(extra="ignore")

    session_id: str = Field(description="Conversation session ID")
    user_id: str = Field(description="Owner user ID")
    model_id: str = Field(description="LLM model used")
    input_tokens: int = Field(description="Total input tokens consumed")
    output_tokens: int = Field(description="Total output tokens consumed")
    total_cost: float = Field(description="Total cost in USD")
    invocation_count: int = Field(description="Number of LLM invocations")
    latency_ms: int | None = Field(default=None, description="End-to-end execution time in milliseconds")
    created_at: str = Field(description="Creation timestamp (Unix)")
    updated_at: str = Field(description="Last update timestamp (Unix)")


class CostListResponse(BaseModel):
    """Paginated list of cost records."""

    costs: list[CostRecord] = Field(default_factory=list)
    count: int = Field(description="Number of records returned")


class ModelCostBreakdown(BaseModel):
    """Cost breakdown for a single model."""

    model_id: str = Field(description="LLM model ID")
    input_tokens: int = Field(description="Total input tokens for this model")
    output_tokens: int = Field(description="Total output tokens for this model")
    total_cost: float = Field(description="Total cost in USD for this model")
    invocation_count: int = Field(description="Total invocations for this model")
    session_count: int = Field(description="Number of sessions using this model")


class CostSummaryResponse(BaseModel):
    """Aggregated cost summary with per-model breakdown."""

    user_id: str = Field(description="Owner user ID")
    total_input_tokens: int = Field(description="Total input tokens across all sessions")
    total_output_tokens: int = Field(description="Total output tokens across all sessions")
    total_cost: float = Field(description="Total cost in USD")
    total_invocations: int = Field(description="Total LLM invocations")
    total_sessions: int = Field(description="Total number of sessions")
    by_model: list[ModelCostBreakdown] = Field(
        default_factory=list,
        description="Cost breakdown per model",
    )
