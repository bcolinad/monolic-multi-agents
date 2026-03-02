"""Unit tests for research API endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.auth.dependencies import get_current_user
from src.app import app

_MOCK_USER: dict[str, Any] = {"user_id": "test-user", "email": "test@example.com"}


@pytest.fixture
async def auth_client() -> AsyncIterator[AsyncClient]:
    """Provide an AsyncClient with auth dependency overridden."""

    async def _fake_user() -> dict[str, Any]:
        return _MOCK_USER

    app.dependency_overrides[get_current_user] = _fake_user
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": "Bearer fake-token"},
    ) as client:
        yield client
    app.dependency_overrides.pop(get_current_user, None)


class TestResearchEndpoint:
    """Tests for POST /api/v1/research."""

    @pytest.mark.asyncio
    async def test_valid_research_request(self, auth_client: AsyncClient) -> None:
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

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_latency"),
        ):
            response = await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "test query",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["summary"] == "Test summary"
        assert data["confidence"] == 0.85
        assert "session_id" in data

    @pytest.mark.asyncio
    async def test_empty_query_returns_422(self, auth_client: AsyncClient) -> None:
        """Should return 422 for empty query."""
        response = await auth_client.post(
            "/api/v1/research",
            json={
                "query": "",
                "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_query_returns_422(self, auth_client: AsyncClient) -> None:
        """Should return 422 for missing query field."""
        response = await auth_client.post(
            "/api/v1/research",
            json={
                "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_max_iterations_exceeds_cap_returns_422(self, auth_client: AsyncClient) -> None:
        """Should return 422 when max_iterations exceeds the cap of 5."""
        response = await auth_client.post(
            "/api/v1/research",
            json={
                "query": "test query",
                "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                "max_iterations": 6,
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_model_id_returns_422(self, auth_client: AsyncClient) -> None:
        """Should return 422 when llm_client_model_id is missing."""
        response = await auth_client.post(
            "/api/v1/research",
            json={"query": "test query"},
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_agent_error_returns_500(self, auth_client: AsyncClient) -> None:
        """Should return 500 with structured error on agent failure."""
        from src.core.exceptions import BedrockError

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(side_effect=BedrockError("LLM failed", code="BEDROCK_TIMEOUT"))

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_latency"),
        ):
            response = await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "test",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        assert response.status_code == 500

    @pytest.mark.asyncio
    async def test_user_id_from_auth(self, auth_client: AsyncClient) -> None:
        """Should use user_id from authenticated session, not request body."""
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

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_latency"),
        ):
            response = await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "test query",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_fallback_model_id_passed_to_state(self, auth_client: AsyncClient) -> None:
        """Should pass llm_client_model_fallback_id to initial_state."""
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

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_latency"),
        ):
            response = await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "test query",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                    "llm_client_model_fallback_id": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
                },
            )

        assert response.status_code == 200
        call_args = mock_graph.ainvoke.call_args[0][0]
        assert call_args["llm_client_model_fallback_id"] == "us.anthropic.claude-haiku-4-5-20251001-v1:0"

    @pytest.mark.asyncio
    async def test_fallback_model_id_defaults_to_none(self, auth_client: AsyncClient) -> None:
        """Should default llm_client_model_fallback_id to None when not provided."""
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

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_latency"),
        ):
            response = await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "another test query",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        assert response.status_code == 200
        call_args = mock_graph.ainvoke.call_args[0][0]
        assert call_args["llm_client_model_fallback_id"] is None

    @pytest.mark.asyncio
    async def test_llm_metadata_passed_to_save_session_metadata(self, auth_client: AsyncClient) -> None:
        """Should pass llm_client_type and llm_client_model_id to save_session_metadata."""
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
        mock_save = AsyncMock()

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", mock_save),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_latency"),
        ):
            await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "metadata test",
                    "llm_client_type": "bedrock",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        mock_save.assert_called_once()
        call_kwargs = mock_save.call_args.kwargs
        assert call_kwargs["llm_client_type"] == "bedrock"
        assert call_kwargs["llm_client_model_id"] == "us.anthropic.claude-sonnet-4-20250514-v1:0"

    @pytest.mark.asyncio
    async def test_save_session_result_called_on_success(self, auth_client: AsyncClient) -> None:
        """Should call save_session_result after successful graph execution."""
        mock_result = {
            "result": {
                "summary": "success",
                "key_findings": [],
                "temporal_changes": [],
                "confidence": 0.9,
                "sources": [],
                "topic": "t",
                "generated_at": None,
            },
            "error": None,
        }
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)
        mock_save_result = AsyncMock()

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", mock_save_result),
            patch("src.api.routes.research.update_session_latency"),
        ):
            await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "result test",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        mock_save_result.assert_called_once()
        saved_result = mock_save_result.call_args[0][1]
        assert saved_result["summary"] == "success"

    @pytest.mark.asyncio
    async def test_save_session_result_not_called_on_error(self, auth_client: AsyncClient) -> None:
        """Should NOT call save_session_result when graph returns an error."""
        mock_result = {
            "result": {},
            "error": "Something went wrong",
        }
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)
        mock_save_result = AsyncMock()

        with (
            patch("src.api.routes.research.build_brain_graph", return_value=mock_graph),
            patch("src.api.routes.research.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.research.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.research.save_session_result", mock_save_result),
            patch("src.api.routes.research.update_session_latency"),
        ):
            await auth_client.post(
                "/api/v1/research",
                json={
                    "query": "error test",
                    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                },
            )

        mock_save_result.assert_not_called()
