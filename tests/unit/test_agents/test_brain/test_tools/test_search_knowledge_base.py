"""Unit tests for search_knowledge_base tool."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.brain.tools.search_knowledge_base import search_knowledge_base
from src.core.exceptions import ResearchError


class TestSearchKnowledgeBase:
    """Tests for the search_knowledge_base tool."""

    @pytest.mark.asyncio
    async def test_successful_search(self, mock_vector_store: MagicMock) -> None:
        """Should return top-k results from OpenSearch."""
        with patch("src.agents.brain.tools.search_knowledge_base.get_vector_store", return_value=mock_vector_store):
            results = await search_knowledge_base.ainvoke({"query": "quantum computing", "top_k": 5})
        assert len(results) == 1
        assert results[0]["content"] == "Test document content about quantum computing."
        assert results[0]["score"] == 0.95

    @pytest.mark.asyncio
    async def test_empty_results(self) -> None:
        """Should return empty list when no documents match."""
        store = MagicMock()
        store.asimilarity_search_with_score = AsyncMock(return_value=[])

        with patch("src.agents.brain.tools.search_knowledge_base.get_vector_store", return_value=store):
            results = await search_knowledge_base.ainvoke({"query": "nonexistent topic", "top_k": 5})
        assert results == []

    @pytest.mark.asyncio
    async def test_connection_error_raises_research_error(self) -> None:
        """Should raise ResearchError after retries exhaust on connection failure."""
        store = MagicMock()
        store.asimilarity_search_with_score = AsyncMock(side_effect=ConnectionError("connection refused"))

        with patch("src.agents.brain.tools.search_knowledge_base.get_vector_store", return_value=store):
            with pytest.raises(ResearchError, match="Knowledge base search failed"):
                await search_knowledge_base.ainvoke({"query": "test", "top_k": 5})
