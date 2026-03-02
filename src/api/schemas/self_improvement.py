"""Pydantic schemas for Self-Improvement API endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ── Evaluation Schemas ───────────────────────────────
class TriggerEvaluationRequest(BaseModel):
    """Request to manually trigger evaluation for a session."""

    session_id: str = Field(min_length=1, description="Session ID to evaluate")


class EvaluationResponse(BaseModel):
    """Response for a single evaluation record."""

    evaluation_id: str
    session_id: str
    user_id: str
    query: str
    topic: str = ""
    model_id: str = ""
    provider: str = ""
    relevancy_score: str = "0.0"
    faithfulness_score: str = "0.0"
    hallucination_score: str = "0.0"
    confidence_score: str = "0.0"
    relevancy_passed: bool = False
    faithfulness_passed: bool = False
    hallucination_passed: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    iteration_count: int = 0
    intent: str = ""
    routed_agents: list[str] = Field(default_factory=list)
    error: str | None = None
    langsmith_run_id: str | None = None
    created_at: str = ""
    evaluated_at: str = ""


class EvaluationListResponse(BaseModel):
    """Response for listing evaluation records."""

    evaluations: list[EvaluationResponse]
    count: int


# ── Analysis Schemas ─────────────────────────────────
class GenerateReportRequest(BaseModel):
    """Request to generate an analysis report."""

    prompt_name: str = Field(default="", description="Filter evaluations by prompt name")
    window_hours: int = Field(default=24, ge=1, le=720, description="Time window in hours")


class AnalysisReportResponse(BaseModel):
    """Response for a single analysis report."""

    report_id: str
    report_type: str
    time_window_start: str
    time_window_end: str
    evaluation_count: int
    prompt_name: str = ""
    avg_relevancy: str = "0.0"
    avg_faithfulness: str = "0.0"
    avg_hallucination: str = "0.0"
    avg_confidence: str = "0.0"
    pass_rate: str = "0.0"  # noqa: S105
    error_patterns: list[dict[str, Any]] = Field(default_factory=list)
    quality_trends: list[dict[str, Any]] = Field(default_factory=list)
    improvement_areas: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str = ""
    created_by: str = ""


class AnalysisReportListResponse(BaseModel):
    """Response for listing analysis reports."""

    reports: list[AnalysisReportResponse]
    count: int


class QualityHistoryEntry(BaseModel):
    """A single quality snapshot entry."""

    timestamp: float
    relevancy_score: float = 0.0
    faithfulness_score: float = 0.0
    hallucination_score: float = 0.0
    confidence_score: float = 0.0


class QualityHistoryResponse(BaseModel):
    """Response for quality metrics over time."""

    prompt_name: str
    hours: int
    entries: list[QualityHistoryEntry]


# ── Proposal Schemas ─────────────────────────────────
class GenerateProposalRequest(BaseModel):
    """Request to generate a prompt improvement proposal."""

    report_id: str = Field(min_length=1, description="Analysis report to base the proposal on")
    prompt_name: str = Field(min_length=1, description="Name of the prompt to improve")


class ReviewProposalRequest(BaseModel):
    """Request to review (approve/reject) a proposal."""

    decision: Literal["approved", "rejected"] = Field(description="Review decision")
    notes: str = Field(default="", max_length=2000, description="Optional reviewer notes")


class ProposalResponse(BaseModel):
    """Response for a single prompt proposal."""

    proposal_id: str
    prompt_name: str
    report_id: str
    current_prompt: str = ""
    proposed_prompt: str = ""
    change_description: str = ""
    expected_improvement: str = ""
    safety_status: str = "pending"
    bedrock_guardrail_result: dict[str, Any] | None = None
    vertexai_safety_result: dict[str, Any] | None = None
    review_status: str = "pending"
    reviewed_by: str | None = None
    reviewed_at: str | None = None
    review_notes: str | None = None
    created_at: str = ""
    model_id: str = ""
    generation_tokens: int = 0


class ProposalListResponse(BaseModel):
    """Response for listing proposals."""

    proposals: list[ProposalResponse]
    count: int
