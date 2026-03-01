"""Unit tests for core domain types."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from src.core.types import AnalysisResult, Source, TemporalChange, UserContext


class TestTemporalChange:
    """Tests for TemporalChange model."""

    def test_create_temporal_change(self) -> None:
        """TemporalChange should validate and store all fields."""
        tc = TemporalChange(
            entity="AAPL",
            attribute="market_cap",
            old_value="2.8T",
            new_value="3.0T",
            valid_from=datetime(2025, 1, 1),
            source="Bloomberg",
        )
        assert tc.entity == "AAPL"
        assert tc.old_value == "2.8T"
        assert tc.new_value == "3.0T"
        assert tc.valid_to is None

    def test_temporal_change_is_frozen(self) -> None:
        """TemporalChange should be immutable."""
        tc = TemporalChange(
            entity="X",
            attribute="y",
            new_value="z",
            valid_from=datetime.utcnow(),
            source="test",
        )
        with pytest.raises(ValidationError):
            tc.entity = "changed"  # type: ignore[misc]


class TestSource:
    """Tests for Source model."""

    def test_create_source(self) -> None:
        """Source should validate and store all fields."""
        s = Source(title="Test Paper", url="https://example.com", snippet="excerpt", relevance_score=0.9)
        assert s.title == "Test Paper"
        assert s.relevance_score == 0.9

    def test_source_score_bounds(self) -> None:
        """Relevance score must be between 0.0 and 1.0."""
        with pytest.raises(ValueError):
            Source(title="bad", relevance_score=1.5)

        with pytest.raises(ValueError):
            Source(title="bad", relevance_score=-0.1)


class TestAnalysisResult:
    """Tests for AnalysisResult model."""

    def test_create_analysis_result(self) -> None:
        """AnalysisResult should validate all fields."""
        result = AnalysisResult(
            summary="Test summary",
            key_findings=["f1", "f2"],
            confidence=0.85,
            topic="test topic",
        )
        assert result.summary == "Test summary"
        assert len(result.key_findings) == 2
        assert result.confidence == 0.85
        assert result.temporal_changes == []
        assert result.sources == []

    def test_analysis_result_confidence_bounds(self) -> None:
        """Confidence must be between 0.0 and 1.0."""
        with pytest.raises(ValueError):
            AnalysisResult(summary="x", confidence=1.5)

        with pytest.raises(ValueError):
            AnalysisResult(summary="x", confidence=-0.1)

    def test_analysis_result_serialization(self) -> None:
        """AnalysisResult should serialize to JSON-compatible dict."""
        result = AnalysisResult(
            summary="summary",
            key_findings=["a"],
            confidence=0.7,
            topic="test",
        )
        data = result.model_dump(mode="json")
        assert data["summary"] == "summary"
        assert data["confidence"] == 0.7
        assert "generated_at" in data


class TestUserContext:
    """Tests for UserContext model."""

    def test_create_user_context(self) -> None:
        """UserContext should validate all fields."""
        ctx = UserContext(
            user_id="user-123",
            preferences={"language": "en"},
            past_queries=["query 1"],
        )
        assert ctx.user_id == "user-123"
        assert ctx.preferences["language"] == "en"

    def test_user_context_defaults(self) -> None:
        """UserContext should have sensible defaults."""
        ctx = UserContext(user_id="u1")
        assert ctx.preferences == {}
        assert ctx.past_queries == []
