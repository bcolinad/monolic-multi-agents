"""Shared domain types and Pydantic models.

AnalysisResult is the typed output of every agent run.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TemporalChange(BaseModel):
    """A single fact change over time."""

    model_config = ConfigDict(frozen=True)

    entity: str = Field(description="The entity this fact is about")
    attribute: str = Field(description="The attribute that changed")
    old_value: str | None = Field(default=None, description="Previous value")
    new_value: str = Field(description="Current value")
    valid_from: datetime = Field(description="When this fact became valid")
    valid_to: datetime | None = Field(default=None, description="When this fact was superseded")
    source: str = Field(description="Source of this fact")


class Source(BaseModel):
    """A source referenced in the analysis."""

    model_config = ConfigDict(frozen=True)

    title: str = Field(description="Source title or identifier")
    url: str | None = Field(default=None, description="URL if available")
    snippet: str = Field(default="", description="Relevant excerpt from source")
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Relevance score")


class AnalysisResult(BaseModel):
    """Typed output of every agent run.

    This is the canonical output shape of The Brain agent.
    """

    model_config = ConfigDict(frozen=True)

    summary: str = Field(description="Executive summary of the analysis")
    key_findings: list[str] = Field(default_factory=list, description="Bullet-point key findings")
    temporal_changes: list[TemporalChange] = Field(
        default_factory=list,
        description="Tracked fact changes over time",
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score of the analysis")
    sources: list[Source] = Field(default_factory=list, description="Sources used in the analysis")
    topic: str = Field(default="", description="Research topic")
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="Timestamp of generation")


class UserContext(BaseModel):
    """User preferences and context for personalization."""

    model_config = ConfigDict(frozen=True)

    user_id: str = Field(description="Unique user identifier")
    preferences: dict[str, str] = Field(default_factory=dict, description="User preferences")
    past_queries: list[str] = Field(default_factory=list, description="Previous query summaries")
