"""Pydantic models for the Self-Improvement System."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class EvaluationScores(BaseModel):
    """DeepEval metric scores from a single evaluation run."""

    relevancy_score: float = Field(ge=0.0, le=1.0)
    faithfulness_score: float = Field(ge=0.0, le=1.0)
    hallucination_score: float = Field(ge=0.0, le=1.0)
    relevancy_passed: bool
    faithfulness_passed: bool
    hallucination_passed: bool


class EvaluationRecord(BaseModel):
    """Persisted record of a single agent run evaluation."""

    evaluation_id: str
    session_id: str
    user_id: str
    query: str = Field(max_length=500)
    topic: str = ""
    model_id: str = ""
    provider: str = ""
    relevancy_score: float = 0.0
    faithfulness_score: float = 0.0
    hallucination_score: float = 0.0
    confidence_score: float = 0.0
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


class ErrorPattern(BaseModel):
    """Recurring error detected across evaluations."""

    error_message: str
    count: int
    example_session_ids: list[str] = Field(default_factory=list, max_length=5)


class QualityTrend(BaseModel):
    """Quality trend comparison between two time windows."""

    metric_name: str
    current_avg: float
    previous_avg: float
    delta: float
    direction: Literal["improving", "declining", "stable"]


class ImprovementArea(BaseModel):
    """Identified area where prompt quality could improve."""

    metric_name: str
    current_avg: float
    threshold: float
    priority: Literal["high", "medium", "low"]
    description: str


class AnalysisReport(BaseModel):
    """Aggregated analysis of evaluation results over a time window."""

    report_id: str
    report_type: Literal["periodic", "on_demand", "threshold_triggered"]
    time_window_start: str
    time_window_end: str
    evaluation_count: int
    prompt_name: str = ""
    avg_relevancy: float = 0.0
    avg_faithfulness: float = 0.0
    avg_hallucination: float = 0.0
    avg_confidence: float = 0.0
    pass_rate: float = 0.0
    error_patterns: list[ErrorPattern] = Field(default_factory=list)
    quality_trends: list[QualityTrend] = Field(default_factory=list)
    improvement_areas: list[ImprovementArea] = Field(default_factory=list)
    created_at: str = ""
    created_by: str = ""


class PromptProposal(BaseModel):
    """LLM-generated prompt improvement proposal awaiting human review."""

    proposal_id: str
    prompt_name: str
    report_id: str
    current_prompt: str
    proposed_prompt: str
    change_description: str
    expected_improvement: str
    safety_status: Literal["pending", "passed", "failed", "error"] = "pending"
    bedrock_guardrail_result: dict[str, str | list[str]] | None = None
    vertexai_safety_result: dict[str, str | list[str]] | None = None
    review_status: Literal["pending", "approved", "rejected", "deployed"] = "pending"
    reviewed_by: str | None = None
    reviewed_at: str | None = None
    review_notes: str | None = None
    created_at: str = ""
    model_id: str = ""
    generation_tokens: int = 0
