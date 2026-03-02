"""Base types for the multi-agent system.

Defines agent metadata and runtime statistics as Pydantic models.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class AgentMetadata(BaseModel, frozen=True):
    """Immutable metadata describing a registered agent."""

    name: str = Field(description="Unique agent name (e.g. 'brain', 'voice')")
    description: str = Field(description="Human-readable description")
    model_id: str = Field(default="configurable", description="Default LLM model ID")
    version: str = Field(default="1.0.0", description="Agent version")


class AgentStats(BaseModel):
    """Mutable runtime statistics for a registered agent."""

    invocation_count: int = Field(default=0, ge=0)
    total_duration_ms: int = Field(default=0, ge=0)
    total_estimated_cost: float = Field(default=0.0, ge=0.0)

    @property
    def avg_duration_ms(self) -> float:
        """Average invocation duration in milliseconds."""
        if self.invocation_count == 0:
            return 0.0
        return self.total_duration_ms / self.invocation_count
