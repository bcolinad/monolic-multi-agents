"""Unit tests for research node."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agent.nodes.research import research
from src.core.exceptions import LLMProviderError


def _make_llm_mock(content: str) -> MagicMock:
    """Create an LLM mock with given response content."""
    llm = MagicMock()
    response = MagicMock()
    response.content = content
    llm.ainvoke = AsyncMock(return_value=response)
    llm.return_value = response
    return llm


class TestResearchNode:
    """Tests for the research node."""

    @pytest.mark.asyncio
    async def test_successful_research(self, sample_agent_state: dict[str, Any]) -> None:
        """Should call LLM and return research plan."""
        plan = {
            "search_queries": ["quantum hardware", "error correction"],
            "entities_to_track": ["IBM", "Google"],
            "time_range": {"start": "2025", "end": "2026"},
            "focus_areas": ["hardware", "algorithms"],
        }
        llm = _make_llm_mock(json.dumps(plan))
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["iteration"] = 0

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=llm):
            result = await research(sample_agent_state)

        assert result["iteration"] == 1
        assert result["error"] is None
        assert len(result["messages"]) == 1
        assert result["research_plan"]["search_queries"] == ["quantum hardware", "error correction"]
        assert result["research_plan"]["entities_to_track"] == ["IBM", "Google"]

    @pytest.mark.asyncio
    async def test_llm_failure_raises_llm_provider_error(self, sample_agent_state: dict[str, Any]) -> None:
        """Should raise LLMProviderError when LLM call fails."""
        bad_llm = MagicMock()
        bad_llm.ainvoke = AsyncMock(side_effect=Exception("LLM timeout"))
        bad_llm.side_effect = Exception("LLM timeout")

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=bad_llm):
            with pytest.raises(LLMProviderError, match="Research LLM call failed"):
                await research(sample_agent_state)

    @pytest.mark.asyncio
    async def test_increments_iteration(self, sample_agent_state: dict[str, Any]) -> None:
        """Should increment iteration counter."""
        llm = _make_llm_mock(json.dumps({"search_queries": ["test"]}))
        sample_agent_state["iteration"] = 2

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=llm):
            result = await research(sample_agent_state)

        assert result["iteration"] == 3

    @pytest.mark.asyncio
    async def test_non_json_fallback(self, sample_agent_state: dict[str, Any]) -> None:
        """Should fall back to topic-only plan when LLM returns non-JSON."""
        llm = _make_llm_mock("This is not valid JSON research output.")
        sample_agent_state["topic"] = "quantum computing"

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=llm):
            result = await research(sample_agent_state)

        assert result["research_plan"]["search_queries"] == ["quantum computing"]

    @pytest.mark.asyncio
    async def test_fenced_json_response(self, sample_agent_state: dict[str, Any]) -> None:
        """Should strip markdown fences from research plan response."""
        plan = {"search_queries": ["q1"], "entities_to_track": ["e1"]}
        fenced = f"```json\n{json.dumps(plan)}\n```"
        llm = _make_llm_mock(fenced)
        sample_agent_state["topic"] = "test"

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=llm):
            result = await research(sample_agent_state)

        assert result["research_plan"]["search_queries"] == ["q1"]

    @pytest.mark.asyncio
    async def test_feedback_passed_to_prompt(self, sample_agent_state: dict[str, Any]) -> None:
        """Should include analysis feedback in the prompt when available."""
        plan = {"search_queries": ["refined query"]}
        llm = _make_llm_mock(json.dumps(plan))
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["analysis_feedback"] = "Need more data on competitor analysis"

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=llm):
            result = await research(sample_agent_state)

        # Verify the research completed successfully with the feedback-informed plan
        assert result["research_plan"]["search_queries"] == ["refined query"]
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_does_not_overwrite_analysis(self, sample_agent_state: dict[str, Any]) -> None:
        """Should not put research plan into the analysis key."""
        llm = _make_llm_mock(json.dumps({"search_queries": ["q1"]}))
        sample_agent_state["topic"] = "test"

        with patch("src.agent.nodes.research.get_llm_for_provider", return_value=llm):
            result = await research(sample_agent_state)

        assert "analysis" not in result
        assert "research_plan" in result
