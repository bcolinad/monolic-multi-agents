"""Unit tests for get_current_user authentication dependency."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app
from src.config import Settings


def _settings_jwt_only() -> Settings:
    return Settings(
        app_env="local",
        jwt_secret_key="test-jwt-secret-for-dep-tests-1234",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=60,
        jwt_refresh_token_expire_minutes=120,
        api_key="",
        _env_file=None,  # type: ignore[call-arg]
    )


def _settings_api_key_only() -> Settings:
    return Settings(
        app_env="local",
        jwt_secret_key="",
        api_key="test-api-key",
        _env_file=None,  # type: ignore[call-arg]
    )


def _settings_both() -> Settings:
    return Settings(
        app_env="local",
        jwt_secret_key="test-jwt-secret-for-dep-tests-1234",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=60,
        jwt_refresh_token_expire_minutes=120,
        api_key="test-api-key",
        _env_file=None,  # type: ignore[call-arg]
    )


def _settings_no_auth() -> Settings:
    return Settings(
        app_env="local",
        jwt_secret_key="",
        api_key="",
        _env_file=None,  # type: ignore[call-arg]
    )


def _mock_redis() -> AsyncMock:
    """Return a mock Redis client that reports no blacklisted tokens."""
    mock = AsyncMock()
    mock.exists = AsyncMock(return_value=0)
    return mock


class TestGetCurrentUser:
    """Tests for the get_current_user dependency via the /models endpoint."""

    @pytest.mark.asyncio
    async def test_jwt_bearer_valid(self) -> None:
        settings = _settings_jwt_only()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.dependencies.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=_mock_redis()),
            patch("src.api.routes.models.list_available_models", return_value={"bedrock": ["m1"]}),
        ):
            from src.api.auth.jwt_handler import create_access_token

            token = create_access_token("user-1", "test@example.com")
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_api_key_fallback(self) -> None:
        settings = _settings_api_key_only()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.dependencies.get_settings", return_value=settings),
            patch("src.api.routes.models.list_available_models", return_value={"bedrock": ["m1"]}),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models", headers={"X-API-Key": "test-api-key"})
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_no_credentials_returns_401(self) -> None:
        settings = _settings_both()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.dependencies.get_settings", return_value=settings),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_auth_disabled_passes_through(self) -> None:
        settings = _settings_no_auth()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.dependencies.get_settings", return_value=settings),
            patch("src.api.routes.models.list_available_models", return_value={"bedrock": ["m1"]}),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_request_state_caching_prevents_double_validation(self) -> None:
        """When get_current_user runs at router-level and endpoint-level,
        the second call should return the cached user from request.state."""
        settings = _settings_jwt_only()
        mock_redis = _mock_redis()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.dependencies.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
            patch("src.api.routes.models.list_available_models", return_value={"bedrock": ["m1"]}),
        ):
            from src.api.auth.jwt_handler import create_access_token

            token = create_access_token("user-1", "test@example.com")
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        # Redis exists should only be called once (for decode_token blacklist check),
        # not twice, proving the caching works
        assert mock_redis.exists.await_count == 1
