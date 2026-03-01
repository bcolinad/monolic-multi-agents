"""Unit tests for research API endpoints."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app


class TestResearchEndpoint:
    """Tests for POST /api/v1/research."""

    @pytest.mark.asyncio
    async def test_valid_research_request(self) -> None:
        """Should return 200 with analysis result for valid request."""
        mock_result = {
            "messages": [],
            "result": {
                "summary": "Test summary",
                "key_findings": ["Finding 1"],
                "temporal_changes": [],
                "confidence": 0.85,
                "sources": [],
                "topic": "test",
                "generated_at": "2026-01-01T00:00:00",
            },
            "error": None,
        }

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("src.api.routes.research.build_graph", return_value=mock_graph):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/research",
                    json={"query": "test query", "user_id": "user-123"},
                )

        assert response.status_code == 200
        data = response.json()
        assert data["summary"] == "Test summary"
        assert data["confidence"] == 0.85
        assert "session_id" in data

    @pytest.mark.asyncio
    async def test_empty_query_returns_422(self) -> None:
        """Should return 422 for empty query."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/research",
                json={"query": "", "user_id": "user-123"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_query_returns_422(self) -> None:
        """Should return 422 for missing query field."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/research",
                json={"user_id": "user-123"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_agent_error_returns_500(self) -> None:
        """Should return 500 with structured error on agent failure."""
        from src.core.exceptions import BedrockError

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(side_effect=BedrockError("LLM failed", code="BEDROCK_TIMEOUT"))

        with patch("src.api.routes.research.build_graph", return_value=mock_graph):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/research",
                    json={"query": "test", "user_id": "u1"},
                )

        assert response.status_code == 500

    @pytest.mark.asyncio
    async def test_default_user_id(self) -> None:
        """Should use 'anonymous' as default user_id."""
        mock_result = {
            "result": {
                "summary": "s",
                "key_findings": [],
                "temporal_changes": [],
                "confidence": 0.5,
                "sources": [],
                "topic": "t",
                "generated_at": None,
            },
            "error": None,
        }
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("src.api.routes.research.build_graph", return_value=mock_graph):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/research",
                    json={"query": "test query"},
                )

        assert response.status_code == 200
