"""Unit tests for analyze node."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agent.nodes.analyze import analyze
from src.core.exceptions import BedrockError


class TestAnalyzeNode:
    """Tests for the analyze node."""

    @pytest.mark.asyncio
    async def test_successful_analysis(self, sample_agent_state: dict[str, Any]) -> None:
        """Should produce structured analysis from LLM."""
        llm = MagicMock()
        response = MagicMock()
        response.content = json.dumps(
            {
                "summary": "Test summary",
                "key_findings": ["f1"],
                "temporal_changes": [],
                "confidence": 0.85,
                "sources": [],
                "needs_more_info": False,
            }
        )
        llm.ainvoke = AsyncMock(return_value=response)

        sample_agent_state["topic"] = "test topic"
        sample_agent_state["retrieved_context"] = [{"content": "doc1"}]

        with patch("src.agent.nodes.analyze.get_llm", return_value=llm):
            result = await analyze(sample_agent_state)

        assert result["error"] is None
        assert result["needs_more_info"] is False
        assert "Test summary" in result["analysis"]

    @pytest.mark.asyncio
    async def test_needs_more_info_flag(self, sample_agent_state: dict[str, Any]) -> None:
        """Should set needs_more_info when LLM indicates it."""
        llm = MagicMock()
        response = MagicMock()
        response.content = json.dumps(
            {
                "summary": "Partial",
                "needs_more_info": True,
                "confidence": 0.3,
            }
        )
        llm.ainvoke = AsyncMock(return_value=response)

        with patch("src.agent.nodes.analyze.get_llm", return_value=llm):
            result = await analyze(sample_agent_state)

        assert result["needs_more_info"] is True

    @pytest.mark.asyncio
    async def test_non_json_response(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle non-JSON LLM response gracefully."""
        llm = MagicMock()
        response = MagicMock()
        response.content = "This is not JSON but a plain text response."
        llm.ainvoke = AsyncMock(return_value=response)

        with patch("src.agent.nodes.analyze.get_llm", return_value=llm):
            result = await analyze(sample_agent_state)

        assert result["error"] is None
        assert result["needs_more_info"] is False

    @pytest.mark.asyncio
    async def test_llm_failure_raises_bedrock_error(self, sample_agent_state: dict[str, Any]) -> None:
        """Should raise BedrockError on LLM failure."""
        llm = MagicMock()
        llm.ainvoke = AsyncMock(side_effect=Exception("timeout"))

        with patch("src.agent.nodes.analyze.get_llm", return_value=llm):
            with pytest.raises(BedrockError, match="Analysis LLM call failed"):
                await analyze(sample_agent_state)
