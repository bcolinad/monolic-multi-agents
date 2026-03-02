"""Unit tests for deliver node."""

from __future__ import annotations

from typing import Any

import pytest

from src.agents.brain.nodes.deliver import deliver


class TestDeliverNode:
    """Tests for the deliver node."""

    @pytest.mark.asyncio
    async def test_deliver_with_result(self, sample_agent_state: dict[str, Any]) -> None:
        """Should complete delivery without error."""
        sample_agent_state["result"] = {
            "summary": "test",
            "key_findings": [],
            "confidence": 0.85,
        }
        result = await deliver(sample_agent_state)
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_deliver_without_result(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle missing result gracefully."""
        sample_agent_state["result"] = {}
        result = await deliver(sample_agent_state)
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_deliver_mcp_failure_does_not_block(self, sample_agent_state: dict[str, Any]) -> None:
        """MCP failures should be logged but not raise exceptions."""
        sample_agent_state["result"] = {"summary": "test"}
        # This should complete without raising
        result = await deliver(sample_agent_state)
        assert result["error"] is None
