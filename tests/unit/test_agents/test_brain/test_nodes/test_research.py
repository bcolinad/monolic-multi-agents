"""Unit tests for research node."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.brain.nodes.research import research
from src.core.exceptions import LLMProviderError


def _make_response_mock(content: str) -> MagicMock:
    """Create a mock LLM response with given content."""
    response = MagicMock()
    response.content = content
    return response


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
        response = _make_response_mock(json.dumps(plan))
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["iteration"] = 0

        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await research(sample_agent_state)

        assert result["iteration"] == 1
        assert result["error"] is None
        assert len(result["messages"]) == 1
        assert result["research_plan"]["search_queries"] == ["quantum hardware", "error correction"]
        assert result["research_plan"]["entities_to_track"] == ["IBM", "Google"]

    @pytest.mark.asyncio
    async def test_llm_failure_raises_llm_provider_error(self, sample_agent_state: dict[str, Any]) -> None:
        """Should raise LLMProviderError when LLM call fails."""
        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            side_effect=Exception("LLM timeout"),
        ):
            with pytest.raises(LLMProviderError, match="Research LLM call failed"):
                await research(sample_agent_state)

    @pytest.mark.asyncio
    async def test_increments_iteration(self, sample_agent_state: dict[str, Any]) -> None:
        """Should increment iteration counter."""
        response = _make_response_mock(json.dumps({"search_queries": ["test"]}))
        sample_agent_state["iteration"] = 2

        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await research(sample_agent_state)

        assert result["iteration"] == 3

    @pytest.mark.asyncio
    async def test_non_json_fallback(self, sample_agent_state: dict[str, Any]) -> None:
        """Should fall back to topic-only plan when LLM returns non-JSON."""
        response = _make_response_mock("This is not valid JSON research output.")
        sample_agent_state["topic"] = "quantum computing"

        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await research(sample_agent_state)

        assert result["research_plan"]["search_queries"] == ["quantum computing"]

    @pytest.mark.asyncio
    async def test_fenced_json_response(self, sample_agent_state: dict[str, Any]) -> None:
        """Should strip markdown fences from research plan response."""
        plan = {"search_queries": ["q1"], "entities_to_track": ["e1"]}
        fenced = f"```json\n{json.dumps(plan)}\n```"
        response = _make_response_mock(fenced)
        sample_agent_state["topic"] = "test"

        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await research(sample_agent_state)

        assert result["research_plan"]["search_queries"] == ["q1"]

    @pytest.mark.asyncio
    async def test_feedback_passed_to_prompt(self, sample_agent_state: dict[str, Any]) -> None:
        """Should include analysis feedback in the prompt when available."""
        plan = {"search_queries": ["refined query"]}
        response = _make_response_mock(json.dumps(plan))
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["analysis_feedback"] = "Need more data on competitor analysis"

        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await research(sample_agent_state)

        assert result["research_plan"]["search_queries"] == ["refined query"]
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_does_not_overwrite_analysis(self, sample_agent_state: dict[str, Any]) -> None:
        """Should not put research plan into the analysis key."""
        response = _make_response_mock(json.dumps({"search_queries": ["q1"]}))
        sample_agent_state["topic"] = "test"

        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=response,
        ):
            result = await research(sample_agent_state)

        assert "analysis" not in result
        assert "research_plan" in result

    @pytest.mark.asyncio
    async def test_fallback_model_id_passed(self, sample_agent_state: dict[str, Any]) -> None:
        """Should pass fallback_model_id from state to invoke_llm_with_fallback."""
        response = _make_response_mock(json.dumps({"search_queries": ["q1"]}))
        sample_agent_state["topic"] = "test"
        sample_agent_state["llm_client_model_fallback_id"] = "fallback-model-v1"

        mock_invoke = AsyncMock(return_value=response)
        with patch("src.agents.brain.nodes.research.invoke_llm_with_fallback", mock_invoke):
            await research(sample_agent_state)

        mock_invoke.assert_called_once()
        call_kwargs = mock_invoke.call_args
        assert call_kwargs.kwargs["fallback_model_id"] == "fallback-model-v1"

    @pytest.mark.asyncio
    async def test_llm_provider_error_reraised(self, sample_agent_state: dict[str, Any]) -> None:
        """Should re-raise LLMProviderError directly without wrapping."""
        err = LLMProviderError(
            message="Service temporarily unavailable.",
            code="LLM_ALL_MODELS_EXHAUSTED",
        )
        with patch(
            "src.agents.brain.nodes.research.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            side_effect=err,
        ):
            with pytest.raises(LLMProviderError, match="Service temporarily unavailable"):
                await research(sample_agent_state)
