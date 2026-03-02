"""Unit tests for retrieve_context node."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from src.agents.brain.nodes.retrieve_context import retrieve_context


class TestRetrieveContextNode:
    """Tests for the retrieve_context node."""

    @pytest.mark.asyncio
    async def test_successful_retrieval(self, sample_agent_state: dict[str, Any]) -> None:
        """Should retrieve context from all three sources."""
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["user_id"] = "user-123"
        sample_agent_state["research_plan"] = {
            "search_queries": ["quantum computing"],
            "entities_to_track": ["QC"],
        }

        mock_kb_results = [{"content": "doc1", "metadata": {}, "score": 0.9}]
        mock_facts = [{"entity": "QC", "attribute": "qubits", "value": "1000"}]
        mock_user_ctx = {"user_id": "user-123", "preferences": {}, "past_queries": []}

        with (
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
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
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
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
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(side_effect=Exception("fail"))
            mock_query.ainvoke = AsyncMock(side_effect=Exception("fail"))
            mock_ctx.ainvoke = AsyncMock(side_effect=Exception("fail"))

            result = await retrieve_context(sample_agent_state)

        assert result["error"] is None
        assert result["retrieved_context"] == []
        assert result["temporal_facts"] == []
        assert result["user_context"] == {}

    @pytest.mark.asyncio
    async def test_multi_query_search(self, sample_agent_state: dict[str, Any]) -> None:
        """Should search knowledge base with each query from research plan."""
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["research_plan"] = {
            "search_queries": ["quantum hardware", "error correction", "quantum advantage"],
        }

        call_count = 0

        async def mock_search_invoke(args: dict[str, Any]) -> list[dict[str, Any]]:
            nonlocal call_count
            call_count += 1
            return [{"content": f"result for {args['query']}", "score": 0.9}]

        with (
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(side_effect=mock_search_invoke)
            mock_query.ainvoke = AsyncMock(return_value=[])
            mock_ctx.ainvoke = AsyncMock(return_value={})

            result = await retrieve_context(sample_agent_state)

        assert call_count == 3
        assert len(result["retrieved_context"]) == 3

    @pytest.mark.asyncio
    async def test_entity_specific_temporal_queries(self, sample_agent_state: dict[str, Any]) -> None:
        """Should query temporal facts for each entity from research plan."""
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["research_plan"] = {
            "search_queries": ["test"],
            "entities_to_track": ["IBM", "Google"],
        }

        queried_entities: list[str] = []

        async def mock_query_invoke(args: dict[str, Any]) -> list[dict[str, Any]]:
            queried_entities.append(args["entity"])
            return [{"entity": args["entity"], "attribute": "qubits", "value": "100"}]

        with (
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(return_value=[])
            mock_query.ainvoke = AsyncMock(side_effect=mock_query_invoke)
            mock_ctx.ainvoke = AsyncMock(return_value={})

            result = await retrieve_context(sample_agent_state)

        assert queried_entities == ["IBM", "Google"]
        assert len(result["temporal_facts"]) == 2

    @pytest.mark.asyncio
    async def test_deduplicates_documents(self, sample_agent_state: dict[str, Any]) -> None:
        """Should deduplicate retrieved documents by content."""
        sample_agent_state["topic"] = "test"
        sample_agent_state["research_plan"] = {
            "search_queries": ["query1", "query2"],
        }

        # Both queries return the same document
        same_doc = [{"content": "duplicate content", "score": 0.9}]

        with (
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(return_value=same_doc)
            mock_query.ainvoke = AsyncMock(return_value=[])
            mock_ctx.ainvoke = AsyncMock(return_value={})

            result = await retrieve_context(sample_agent_state)

        assert len(result["retrieved_context"]) == 1

    @pytest.mark.asyncio
    async def test_fallback_to_topic_when_no_plan(self, sample_agent_state: dict[str, Any]) -> None:
        """Should fall back to topic search when research_plan has no queries."""
        sample_agent_state["topic"] = "quantum computing"
        sample_agent_state["research_plan"] = {}

        with (
            patch("src.agents.brain.nodes.retrieve_context.search_knowledge_base") as mock_search,
            patch("src.agents.brain.nodes.retrieve_context.query_temporal_facts") as mock_query,
            patch("src.agents.brain.nodes.retrieve_context.get_user_context") as mock_ctx,
        ):
            mock_search.ainvoke = AsyncMock(return_value=[{"content": "topic result"}])
            mock_query.ainvoke = AsyncMock(return_value=[])
            mock_ctx.ainvoke = AsyncMock(return_value={})

            await retrieve_context(sample_agent_state)

        # Should have searched using the topic as fallback
        mock_search.ainvoke.assert_called_once()
        call_args = mock_search.ainvoke.call_args[0][0]
        assert call_args["query"] == "quantum computing"
