"""Unit tests for models API endpoint."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app
from src.core.exceptions import LLMProviderError


class TestModelsEndpoint:
    """Tests for GET /api/v1/models."""

    @pytest.mark.asyncio
    async def test_list_all_models(self) -> None:
        """Should return models for all providers."""
        mock_result = {
            "bedrock": ["us.anthropic.claude-sonnet-4-20250514-v1:0"],
            "vertexai": ["gemini-2.0-flash"],
        }
        with patch("src.api.routes.models.list_available_models", return_value=mock_result):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models")

        assert response.status_code == 200
        data = response.json()
        assert "bedrock" in data["models"]
        assert "vertexai" in data["models"]

    @pytest.mark.asyncio
    async def test_list_models_filtered_by_provider(self) -> None:
        """Should return models for a specific provider only."""
        mock_result = {"bedrock": ["us.anthropic.claude-sonnet-4-20250514-v1:0"]}
        with patch("src.api.routes.models.list_available_models", return_value=mock_result):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models?llm_client_type=bedrock")

        assert response.status_code == 200
        data = response.json()
        assert "bedrock" in data["models"]
        assert "vertexai" not in data["models"]

    @pytest.mark.asyncio
    async def test_list_models_unsupported_provider(self) -> None:
        """Should return 400 for unsupported provider."""
        with patch(
            "src.api.routes.models.list_available_models",
            side_effect=LLMProviderError(
                message="Unsupported LLM provider: openai",
                code="UNSUPPORTED_LLM_PROVIDER",
            ),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models?llm_client_type=openai")

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_list_models_api_failure(self) -> None:
        """Should return 500 when cloud API call fails."""
        with patch(
            "src.api.routes.models.list_available_models",
            side_effect=LLMProviderError(
                message="Bedrock list_foundation_models failed",
                code="BEDROCK_LIST_MODELS_ERROR",
            ),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models?llm_client_type=bedrock")

        assert response.status_code == 500
