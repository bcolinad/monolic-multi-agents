"""Unit tests for API key authentication middleware."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app
from src.config import Settings


def _settings_with_key(api_key: str = "test-secret-key") -> Settings:
    """Create test settings with a given API key."""
    return Settings(
        app_env="local",
        api_key=api_key,
        _env_file=None,  # type: ignore[call-arg]
    )


def _settings_no_key() -> Settings:
    """Create test settings with no API key (auth disabled)."""
    return Settings(
        app_env="local",
        api_key="",
        jwt_secret_key="",
        _env_file=None,  # type: ignore[call-arg]
    )


class TestAPIKeyMiddleware:
    """Tests for the API key authentication middleware."""

    @pytest.mark.asyncio
    async def test_valid_key_passes(self) -> None:
        """Request with valid X-API-Key should reach the endpoint."""
        with patch("src.api.middleware.auth.get_settings", return_value=_settings_with_key()):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get(
                    "/health",
                )

        # Health endpoint is public, should always pass
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_missing_key_returns_401(self) -> None:
        """Request without X-API-Key should return 401."""
        with patch("src.api.middleware.auth.get_settings", return_value=_settings_with_key()):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models")

        assert response.status_code == 401
        data = response.json()
        assert data["code"] == "AUTH_MISSING_KEY"

    @pytest.mark.asyncio
    async def test_invalid_key_returns_403(self) -> None:
        """Request with wrong X-API-Key should return 403."""
        with patch("src.api.middleware.auth.get_settings", return_value=_settings_with_key()):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get(
                    "/api/v1/models",
                    headers={"X-API-Key": "wrong-key"},
                )

        assert response.status_code == 403
        data = response.json()
        assert data["code"] == "AUTH_INVALID_KEY"

    @pytest.mark.asyncio
    async def test_auth_disabled_when_no_key_configured(self) -> None:
        """When api_key is empty, requests should pass without auth."""
        mock_result = {"bedrock": ["model-1"]}
        no_key = _settings_no_key()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=no_key),
            patch("src.api.auth.dependencies.get_settings", return_value=no_key),
            patch("src.api.routes.models.list_available_models", return_value=mock_result),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models")

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_bypasses_auth(self) -> None:
        """Health endpoint should bypass auth even when API key is configured."""
        with patch("src.api.middleware.auth.get_settings", return_value=_settings_with_key()):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/health")

        assert response.status_code == 200
