"""Unit tests for format_output node."""

from __future__ import annotations

import json
from typing import Any

import pytest

from src.agents.brain.nodes.format_output import format_output


class TestFormatOutputNode:
    """Tests for the format_output node."""

    @pytest.mark.asyncio
    async def test_valid_json_analysis(
        self, sample_agent_state: dict[str, Any], sample_analysis_result: dict[str, Any]
    ) -> None:
        """Should parse valid JSON analysis into AnalysisResult."""
        sample_agent_state["analysis"] = json.dumps(sample_analysis_result)
        sample_agent_state["topic"] = "quantum computing"

        result = await format_output(sample_agent_state)

        assert result["error"] is None
        assert result["result"]["summary"] == sample_analysis_result["summary"]
        assert result["result"]["confidence"] == 0.85
        assert len(result["result"]["key_findings"]) == 2

    @pytest.mark.asyncio
    async def test_non_json_analysis_fallback(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle non-JSON analysis with fallback."""
        sample_agent_state["analysis"] = "Plain text analysis without JSON structure."

        result = await format_output(sample_agent_state)

        assert result["error"] is None
        assert result["result"]["confidence"] == 0.5
        assert "Plain text analysis" in result["result"]["summary"]

    @pytest.mark.asyncio
    async def test_empty_analysis(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle empty analysis gracefully."""
        sample_agent_state["analysis"] = ""

        result = await format_output(sample_agent_state)

        assert result["error"] is None
        assert result["result"]["summary"] == "No analysis available"

    @pytest.mark.asyncio
    async def test_temporal_changes_parsed(self, sample_agent_state: dict[str, Any]) -> None:
        """Should parse temporal changes from analysis JSON."""
        analysis = {
            "summary": "test",
            "key_findings": [],
            "temporal_changes": [
                {
                    "entity": "IBM",
                    "attribute": "qubits",
                    "old_value": "100",
                    "new_value": "1000",
                    "valid_from": "2025-06-01T00:00:00",
                    "source": "IBM",
                }
            ],
            "confidence": 0.9,
            "sources": [],
        }
        sample_agent_state["analysis"] = json.dumps(analysis)

        result = await format_output(sample_agent_state)

        assert len(result["result"]["temporal_changes"]) == 1
        assert result["result"]["temporal_changes"][0]["entity"] == "IBM"

    @pytest.mark.asyncio
    async def test_sources_parsed(self, sample_agent_state: dict[str, Any]) -> None:
        """Should parse sources from analysis JSON."""
        analysis = {
            "summary": "test",
            "key_findings": [],
            "temporal_changes": [],
            "confidence": 0.8,
            "sources": [{"title": "Paper A", "snippet": "excerpt", "relevance_score": 0.95}],
        }
        sample_agent_state["analysis"] = json.dumps(analysis)

        result = await format_output(sample_agent_state)

        assert len(result["result"]["sources"]) == 1
        assert result["result"]["sources"][0]["title"] == "Paper A"

    @pytest.mark.asyncio
    async def test_fenced_json_analysis(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle analysis wrapped in markdown fences."""
        analysis = {
            "summary": "Fenced analysis",
            "key_findings": ["f1"],
            "temporal_changes": [],
            "confidence": 0.75,
            "sources": [],
        }
        sample_agent_state["analysis"] = f"```json\n{json.dumps(analysis)}\n```"
        sample_agent_state["topic"] = "test"

        result = await format_output(sample_agent_state)

        assert result["error"] is None
        assert result["result"]["summary"] == "Fenced analysis"
        assert result["result"]["confidence"] == 0.75
