"""Unit tests for analyze node."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.brain.nodes.analyze import MAP_REDUCE_THRESHOLD, _sources_from_context, analyze
from src.core.exceptions import LLMProviderError


def _make_response_mock(content: str) -> MagicMock:
    """Create a mock LLM response with given content."""
    response = MagicMock()
    response.content = content
    return response


class TestAnalyzeNode:
    """Tests for the analyze node."""

    @pytest.mark.asyncio
    async def test_successful_analysis(self, sample_agent_state: dict[str, Any]) -> None:
        """Should produce structured analysis from LLM with sources."""
        response = _make_response_mock(
            json.dumps(
                {
                    "summary": "Test summary",
                    "key_findings": ["f1"],
                    "temporal_changes": [],
                    "confidence": 0.85,
                    "sources": [{"title": "IBM Paper", "snippet": "quantum", "relevance_score": 0.9}],
                    "needs_more_info": False,
                }
            )
        )

        sample_agent_state["topic"] = "test topic"
        sample_agent_state["retrieved_context"] = [
            {"content": "doc1", "metadata": {"title": "IBM Paper"}, "score": 0.9},
        ]

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        assert result["error"] is None
        assert result["needs_more_info"] is False
        assert "Test summary" in result["analysis"]
        parsed = json.loads(result["analysis"])
        assert len(parsed["sources"]) == 1
        assert parsed["sources"][0]["title"] == "IBM Paper"

    @pytest.mark.asyncio
    async def test_needs_more_info_flag(self, sample_agent_state: dict[str, Any]) -> None:
        """Should set needs_more_info when LLM indicates it."""
        response = _make_response_mock(
            json.dumps(
                {
                    "summary": "Partial",
                    "needs_more_info": True,
                    "confidence": 0.3,
                }
            )
        )

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        assert result["needs_more_info"] is True

    @pytest.mark.asyncio
    async def test_non_json_response(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle non-JSON LLM response gracefully."""
        response = _make_response_mock("This is not JSON but a plain text response.")

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        assert result["error"] is None
        assert result["needs_more_info"] is False

    @pytest.mark.asyncio
    async def test_llm_failure_raises_llm_provider_error(self, sample_agent_state: dict[str, Any]) -> None:
        """Should raise LLMProviderError on LLM failure."""
        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            side_effect=Exception("timeout"),
        ):
            with pytest.raises(LLMProviderError, match="Analysis LLM call failed"):
                await analyze(sample_agent_state)

    @pytest.mark.asyncio
    async def test_fenced_json_response(self, sample_agent_state: dict[str, Any]) -> None:
        """Should strip markdown fences from LLM JSON response."""
        inner_json = json.dumps(
            {
                "summary": "Fenced summary",
                "key_findings": ["f1"],
                "temporal_changes": [],
                "confidence": 0.9,
                "sources": [],
                "needs_more_info": False,
            }
        )
        fenced = f"```json\n{inner_json}\n```"
        response = _make_response_mock(fenced)

        sample_agent_state["topic"] = "test topic"

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        assert result["error"] is None
        parsed = json.loads(result["analysis"])
        assert parsed["summary"] == "Fenced summary"

    @pytest.mark.asyncio
    async def test_feedback_populated_when_needs_more_info(self, sample_agent_state: dict[str, Any]) -> None:
        """Should populate analysis_feedback when needs_more_info is True."""
        response = _make_response_mock(
            json.dumps(
                {
                    "summary": "Incomplete",
                    "needs_more_info": True,
                    "confidence": 0.3,
                    "reasoning": "Not enough data on competitors",
                    "information_gaps": ["competitor analysis", "market size data"],
                }
            )
        )

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        assert result["needs_more_info"] is True
        assert "Not enough data on competitors" in result["analysis_feedback"]
        assert "competitor analysis" in result["analysis_feedback"]
        assert "market size data" in result["analysis_feedback"]

    @pytest.mark.asyncio
    async def test_no_feedback_when_analysis_complete(self, sample_agent_state: dict[str, Any]) -> None:
        """Should return empty analysis_feedback when needs_more_info is False."""
        response = _make_response_mock(
            json.dumps(
                {
                    "summary": "Complete",
                    "needs_more_info": False,
                    "confidence": 0.9,
                }
            )
        )

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        assert result["analysis_feedback"] == ""

    @pytest.mark.asyncio
    async def test_single_pass_below_threshold(self, sample_agent_state: dict[str, Any]) -> None:
        """Should use single-pass analysis when docs <= MAP_REDUCE_THRESHOLD."""
        sources = [{"title": f"doc{i}", "snippet": "s", "relevance_score": 0.5} for i in range(MAP_REDUCE_THRESHOLD)]
        response = _make_response_mock(
            json.dumps({"summary": "Direct", "needs_more_info": False, "confidence": 0.8, "sources": sources})
        )

        # Below threshold — no map phase
        sample_agent_state["retrieved_context"] = [{"content": f"doc{i}"} for i in range(MAP_REDUCE_THRESHOLD)]
        sample_agent_state["topic"] = "test"

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            with patch("src.agents.brain.nodes.analyze._map_chunk") as mock_map:
                result = await analyze(sample_agent_state)

        assert result["error"] is None
        # Map phase should not have been called
        mock_map.assert_not_called()

    @pytest.mark.asyncio
    async def test_map_reduce_above_threshold(self, sample_agent_state: dict[str, Any]) -> None:
        """Should use map-reduce when docs > MAP_REDUCE_THRESHOLD."""
        num_docs = MAP_REDUCE_THRESHOLD + 2
        sources = [{"title": f"doc{i}", "snippet": "s", "relevance_score": 0.5} for i in range(num_docs)]
        analysis_json = json.dumps(
            {"summary": "Map-reduced", "needs_more_info": False, "confidence": 0.85, "sources": sources}
        )
        map_result = {
            "chunk_summary": "chunk summary",
            "key_facts": ["f1"],
            "entities_mentioned": [],
            "temporal_data": [],
        }

        response = _make_response_mock(analysis_json)

        sample_agent_state["retrieved_context"] = [{"content": f"doc{i}"} for i in range(num_docs)]
        sample_agent_state["topic"] = "test"

        mock_map = AsyncMock(return_value=map_result)
        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            with patch("src.agents.brain.nodes.analyze._map_chunk", mock_map):
                result = await analyze(sample_agent_state)

        assert result["error"] is None
        # Map should have been called once per document
        assert mock_map.call_count == num_docs
        # Result should contain the reduce output
        parsed = json.loads(result["analysis"])
        assert parsed["summary"] == "Map-reduced"

    @pytest.mark.asyncio
    async def test_sources_fallback_from_context(self, sample_agent_state: dict[str, Any]) -> None:
        """Should inject sources from retrieved_context when LLM returns empty sources."""
        response = _make_response_mock(
            json.dumps(
                {
                    "summary": "Analysis without sources",
                    "key_findings": ["f1"],
                    "confidence": 0.8,
                    "sources": [],
                    "needs_more_info": False,
                }
            )
        )

        sample_agent_state["topic"] = "test topic"
        sample_agent_state["retrieved_context"] = [
            {"content": "Quantum computing content.", "metadata": {"title": "Quantum Paper"}, "score": 0.92},
            {"content": "Another document.", "metadata": {"source": "report.pdf"}, "score": 0.85},
        ]

        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await analyze(sample_agent_state)

        parsed = json.loads(result["analysis"])
        assert len(parsed["sources"]) == 2
        assert parsed["sources"][0]["title"] == "Quantum Paper"
        assert parsed["sources"][0]["relevance_score"] == 0.92
        assert parsed["sources"][1]["title"] == "report.pdf"

    def test_sources_from_context_helper(self) -> None:
        """_sources_from_context should build sources from doc metadata."""
        docs = [
            {"content": "Some content here", "metadata": {"title": "Paper A"}, "score": 0.95},
            {"content": "Other content", "metadata": {"source": "data.csv"}, "score": 0.8},
            {"content": "No meta", "metadata": {}, "score": 0.7},
        ]
        sources = _sources_from_context(docs)
        assert len(sources) == 3
        assert sources[0]["title"] == "Paper A"
        assert sources[0]["relevance_score"] == 0.95
        assert sources[1]["title"] == "data.csv"
        assert sources[2]["title"] == "Unknown source"

    @pytest.mark.asyncio
    async def test_llm_provider_error_reraised(self, sample_agent_state: dict[str, Any]) -> None:
        """Should re-raise LLMProviderError directly without wrapping."""
        err = LLMProviderError(
            message="Service temporarily unavailable.",
            code="LLM_ALL_MODELS_EXHAUSTED",
        )
        with patch(
            "src.agents.brain.nodes.analyze.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            side_effect=err,
        ):
            with pytest.raises(LLMProviderError, match="Service temporarily unavailable"):
                await analyze(sample_agent_state)
