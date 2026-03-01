"""Unit tests for research node."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.agent.nodes.research import research
from src.core.exceptions import BedrockError


class TestResearchNode:
    """Tests for the research node."""

    @pytest.mark.asyncio
    async def test_successful_research(self, sample_agent_state: dict[str, Any], mock_llm: MagicMock) -> None:
        """Should call LLM and return research plan."""
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["iteration"] = 0

        with patch("src.agent.nodes.research.get_llm", return_value=mock_llm):
            result = await research(sample_agent_state)

        assert result["iteration"] == 1
        assert result["error"] is None
        assert len(result["messages"]) == 1

    @pytest.mark.asyncio
    async def test_llm_failure_raises_bedrock_error(self, sample_agent_state: dict[str, Any]) -> None:
        """Should raise BedrockError when LLM call fails."""
        from unittest.mock import AsyncMock

        bad_llm = MagicMock()
        bad_llm.ainvoke = AsyncMock(side_effect=Exception("LLM timeout"))

        with patch("src.agent.nodes.research.get_llm", return_value=bad_llm):
            with pytest.raises(BedrockError, match="Research LLM call failed"):
                await research(sample_agent_state)

    @pytest.mark.asyncio
    async def test_increments_iteration(self, sample_agent_state: dict[str, Any], mock_llm: MagicMock) -> None:
        """Should increment iteration counter."""
        sample_agent_state["iteration"] = 2

        with patch("src.agent.nodes.research.get_llm", return_value=mock_llm):
            result = await research(sample_agent_state)

        assert result["iteration"] == 3
