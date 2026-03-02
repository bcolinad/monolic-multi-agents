"""Unit tests for intake node."""

from __future__ import annotations

from typing import Any

import pytest

from src.agents.brain.nodes.intake import intake


class TestIntakeNode:
    """Tests for the intake node."""

    @pytest.mark.asyncio
    async def test_valid_query(self, sample_agent_state: dict[str, Any]) -> None:
        """Should extract topic and initialize state."""
        result = await intake(sample_agent_state)
        assert result["topic"] == sample_agent_state["query"]
        assert result["error"] is None
        assert result["iteration"] == 0
        assert result["needs_more_info"] is False
        assert len(result["messages"]) == 1

    @pytest.mark.asyncio
    async def test_empty_query(self, sample_agent_state: dict[str, Any]) -> None:
        """Should set error for empty query."""
        sample_agent_state["query"] = ""
        result = await intake(sample_agent_state)
        assert result["error"] is not None
        assert "Empty" in result["error"]

    @pytest.mark.asyncio
    async def test_whitespace_query(self, sample_agent_state: dict[str, Any]) -> None:
        """Should treat whitespace-only query as empty."""
        sample_agent_state["query"] = "   "
        result = await intake(sample_agent_state)
        assert result["error"] is not None

    @pytest.mark.asyncio
    async def test_respects_max_iterations(self, sample_agent_state: dict[str, Any]) -> None:
        """Should use max_iterations from state."""
        sample_agent_state["max_iterations"] = 5
        result = await intake(sample_agent_state)
        assert result["max_iterations"] == 5
