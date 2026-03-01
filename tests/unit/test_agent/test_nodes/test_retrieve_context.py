"""Unit tests for retrieve_context node."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from src.agent.nodes.retrieve_context import retrieve_context


class TestRetrieveContextNode:
    """Tests for the retrieve_context node."""

    @pytest.mark.asyncio
    async def test_successful_retrieval(self, sample_agent_state: dict[str, Any]) -> None:
        """Should retrieve context from all three sources."""
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["user_id"] = "user-123"

        mock_kb_results = [{"content": "doc1", "metadata": {}, "score": 0.9}]
        mock_facts = [{"entity": "QC", "attribute": "qubits", "value": "1000"}]
        mock_user_ctx = {"user_id": "user-123", "preferences": {}, "past_queries": []}

        with (
            patch("src.agent.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agent.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agent.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(return_value=mock_kb_results)
            mock_query.ainvoke = AsyncMock(return_value=mock_facts)
            mock_ctx.ainvoke = AsyncMock(return_value=mock_user_ctx)

            result = await retrieve_context(sample_agent_state)

        assert result["error"] is None
        assert len(result["retrieved_context"]) == 1
        assert len(result["temporal_facts"]) == 1
        assert result["user_context"]["user_id"] == "user-123"

    @pytest.mark.asyncio
    async def test_handles_knowledge_base_failure(self, sample_agent_state: dict[str, Any]) -> None:
        """Should continue even if knowledge base search fails."""
        with (
            patch("src.agent.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agent.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agent.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(side_effect=Exception("OpenSearch down"))
            mock_query.ainvoke = AsyncMock(return_value=[])
            mock_ctx.ainvoke = AsyncMock(return_value={"user_id": "u", "preferences": {}, "past_queries": []})

            result = await retrieve_context(sample_agent_state)

        assert result["error"] is None
        assert result["retrieved_context"] == []

    @pytest.mark.asyncio
    async def test_handles_all_failures_gracefully(self, sample_agent_state: dict[str, Any]) -> None:
        """Should handle failure of all tools gracefully."""
        with (
            patch("src.agent.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agent.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agent.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(side_effect=Exception("fail"))
            mock_query.ainvoke = AsyncMock(side_effect=Exception("fail"))
            mock_ctx.ainvoke = AsyncMock(side_effect=Exception("fail"))

            result = await retrieve_context(sample_agent_state)

        assert result["error"] is None
        assert result["retrieved_context"] == []
        assert result["temporal_facts"] == []
        assert result["user_context"] == {}
