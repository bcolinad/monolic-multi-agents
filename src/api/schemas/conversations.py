"""Pydantic schemas for conversation history endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.api.schemas.agents import AgentLogEntry


class ConversationSummary(BaseModel):
    """Summary of a single conversation session."""

    model_config = ConfigDict(extra="ignore")

    session_id: str = Field(description="Unique session identifier (ULID)")
    user_id: str = Field(description="Owner user ID")
    query: str = Field(description="Original research query")
    status: str = Field(description="Session status (in_progress, completed, failed)")
    created_at: str = Field(description="Creation timestamp (Unix)")
    updated_at: str = Field(description="Last update timestamp (Unix)")
    llm_client_type: str | None = Field(default=None, description="LLM provider (e.g. bedrock)")
    llm_client_model_id: str | None = Field(default=None, description="Model ID used for the session")
    latency_ms: int | None = Field(default=None, description="End-to-end execution time in milliseconds")
    intent: str = Field(default="", description="Classified intent (e.g. research_only, research_and_delivery)")
    routed_agents: list[str] = Field(default_factory=list, description="Ordered list of agents invoked")


class ConversationListResponse(BaseModel):
    """Paginated list of conversations."""

    conversations: list[ConversationSummary] = Field(default_factory=list)
    count: int = Field(description="Number of conversations returned")


class ResearchResult(BaseModel):
    """Research analysis result attached to a conversation."""

    summary: str = Field(default="", description="Executive summary")
    key_findings: list[str] = Field(default_factory=list, description="Key findings")
    temporal_changes: list[dict[str, Any]] = Field(default_factory=list, description="Temporal changes")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confidence score")
    sources: list[dict[str, Any]] = Field(default_factory=list, description="Sources")
    topic: str = Field(default="", description="Research topic")
    generated_at: datetime | None = Field(default=None, description="Generation timestamp")


class ConversationCostSummary(BaseModel):
    """Aggregated cost data for a single conversation session."""

    input_tokens: int = Field(default=0, description="Total input tokens consumed")
    output_tokens: int = Field(default=0, description="Total output tokens consumed")
    total_cost: float = Field(default=0.0, description="Total cost in USD")
    invocation_count: int = Field(default=0, description="Number of LLM invocations")
    model_id: str = Field(default="", description="Model ID used")


class ConversationDetailResponse(ConversationSummary):
    """Full detail of a single conversation."""

    result: ResearchResult | None = Field(default=None, description="Research analysis result")
    cost: ConversationCostSummary | None = Field(default=None, description="Cost data for this session")
    agent_logs: list[AgentLogEntry] = Field(default_factory=list, description="Agent execution audit trail")
    routing_decision: str = Field(default="", description="Human-readable routing explanation")


class ConversationDeleteResponse(BaseModel):
    """Confirmation of conversation deletion."""

    message: str = Field(description="Confirmation message")
    session_id: str = Field(description="Deleted session ID")
