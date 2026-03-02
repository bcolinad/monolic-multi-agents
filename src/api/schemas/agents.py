"""Pydantic schemas for multi-agent API endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentLogEntry(BaseModel):
    """Audit trail entry for an agent execution."""

    model_config = ConfigDict(extra="ignore")

    log_id: str = Field(description="Unique log entry ID (ULID)")
    agent_name: str = Field(description="Agent that was invoked")
    timestamp: datetime | str = Field(description="Execution timestamp")
    duration_ms: int = Field(description="Execution duration in milliseconds")
    estimated_cost: float = Field(default=0.0, description="Estimated cost in USD")
    input_tokens: int = Field(default=0, description="Input tokens consumed")
    output_tokens: int = Field(default=0, description="Output tokens consumed")
    langsmith_trace_id: str | None = Field(default=None, description="LangSmith trace ID")
    status: str = Field(description="Execution status (success/failed)")
    error_detail: str | None = Field(default=None, description="Error detail if failed")


class DeliveryStatus(BaseModel):
    """Delivery result from the Voice agent."""

    slack_delivered: bool = Field(default=False, description="Whether Slack delivery succeeded")
    email_delivered: bool = Field(default=False, description="Whether Email delivery succeeded")
    slack_detail: str = Field(default="", description="Slack delivery detail")
    email_detail: str = Field(default="", description="Email delivery detail")


class SupervisorRequest(BaseModel):
    """Request body for the supervisor endpoint."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "query": "Research AI trends and send to #general",
                    "max_iterations": 3,
                    "llm_client_type": "bedrock",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                }
            ]
        }
    )

    query: str = Field(min_length=1, max_length=5000, description="Research query")
    max_iterations: int = Field(default=3, ge=1, le=5, description="Max research iterations")
    llm_client_type: Literal["bedrock", "vertexai"] = Field(default="bedrock", description="LLM provider")
    llm_client_model_id: str = Field(min_length=1, description="Model ID for the LLM provider")
    llm_client_model_fallback_id: str | None = Field(
        default=None, min_length=1, description="Optional fallback model ID"
    )


class SupervisorResponse(BaseModel):
    """Response body for the supervisor endpoint."""

    session_id: str = Field(description="Unique session identifier")
    status: str = Field(
        default="completed",
        description="Execution status: 'completed', 'clarification_needed', or 'failed'",
    )
    intent: str = Field(default="research_only", description="Classified intent from the supervisor")
    clarification_needed: str | None = Field(
        default=None, description="Clarification message when intent is 'clarification_needed'"
    )
    summary: str = Field(description="Executive summary")
    key_findings: list[str] = Field(default_factory=list, description="Key findings")
    temporal_changes: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score")
    sources: list[dict[str, Any]] = Field(default_factory=list)
    topic: str = Field(default="", description="Research topic")
    generated_at: datetime | None = Field(default=None, description="Generation timestamp")
    routed_agents: list[str] = Field(
        default_factory=list,
        description="Ordered list of agents that were invoked (e.g. ['brain', 'voice'])",
    )
    routing_decision: str = Field(
        default="",
        description=(
            "Human-readable explanation of why the supervisor routed the query "
            "to each agent, including the reasoning behind the routing decision"
        ),
    )
    delivery: DeliveryStatus | None = Field(default=None, description="Delivery status")
    agent_logs: list[AgentLogEntry] = Field(default_factory=list, description="Audit trail")


class VoiceRequest(BaseModel):
    """Request body for direct Voice agent invocation."""

    session_id: str = Field(min_length=1, description="Session identifier")
    query: str = Field(min_length=1, max_length=5000, description="Original research query")
    llm_client_type: Literal["bedrock", "vertexai"] = Field(default="bedrock", description="LLM provider")
    llm_client_model_id: str = Field(min_length=1, description="Model ID for the LLM provider")
    llm_client_model_fallback_id: str | None = Field(
        default=None, min_length=1, description="Optional fallback model ID"
    )
    analysis_result: dict[str, Any] = Field(description="AnalysisResult dict to deliver")


class VoiceResponse(BaseModel):
    """Response body for direct Voice agent invocation."""

    session_id: str = Field(description="Session identifier")
    delivery: DeliveryStatus = Field(description="Delivery result")
    agent_logs: list[AgentLogEntry] = Field(default_factory=list, description="Audit trail")


class AgentInfo(BaseModel):
    """Information about a registered agent."""

    name: str = Field(description="Agent name")
    description: str = Field(description="Agent description")
    model_id: str = Field(description="Default model ID")
    version: str = Field(description="Agent version")
    invocation_count: int = Field(default=0, description="Total invocations")
    avg_duration_ms: float = Field(default=0.0, description="Average duration in ms")
    total_estimated_cost: float = Field(default=0.0, description="Total estimated cost in USD")


class AgentListResponse(BaseModel):
    """Response body for listing active agents."""

    agents: list[AgentInfo] = Field(default_factory=list)
    count: int = Field(description="Number of registered agents")
