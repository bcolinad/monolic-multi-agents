"""Unit tests for auth API routes (login, refresh, and logout)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.auth.passwords import hash_password
from src.app import app
from src.config import Settings

_JWT_SECRET = "test-jwt-secret-for-route-tests-1234"


def _auth_settings() -> Settings:
    return Settings(
        app_env="local",
        jwt_secret_key=_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=60,
        jwt_refresh_token_expire_minutes=120,
        api_key="",
        _env_file=None,  # type: ignore[call-arg]
    )


def _mock_redis() -> AsyncMock:
    """Return a mock Redis client that reports no blacklisted tokens."""
    mock = AsyncMock()
    mock.exists = AsyncMock(return_value=0)
    mock.setex = AsyncMock()
    return mock


_MOCK_USER = {
    "user_id": "u1",
    "email": "admin@example.com",
    "hashed_password": hash_password("correct-password"),
}


class TestLoginRoute:
    """Tests for POST /api/v1/auth/login."""

    @pytest.mark.asyncio
    async def test_login_success(self) -> None:
        settings = _auth_settings()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.routes.auth.get_user_by_email", return_value=_MOCK_USER),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "admin@example.com", "password": "correct-password"},
                )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_login_invalid_credentials(self) -> None:
        settings = _auth_settings()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.routes.auth.get_user_by_email", return_value=_MOCK_USER),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "admin@example.com", "password": "wrong"},
                )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_login_user_not_found(self) -> None:
        settings = _auth_settings()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.routes.auth.get_user_by_email", return_value=None),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "test"},
                )
        assert response.status_code == 401


class TestRefreshRoute:
    """Tests for POST /api/v1/auth/refresh."""

    @pytest.mark.asyncio
    async def test_refresh_success(self) -> None:
        settings = _auth_settings()
        mock_redis = _mock_redis()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            from src.api.auth.jwt_handler import create_access_token, create_refresh_token

            access_token = create_access_token("u1", "admin@example.com")
            refresh_token = create_refresh_token("u1", "admin@example.com")

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": refresh_token},
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    @pytest.mark.asyncio
    async def test_refresh_with_access_token_as_refresh_fails(self) -> None:
        settings = _auth_settings()
        mock_redis = _mock_redis()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            from src.api.auth.jwt_handler import create_access_token

            access_token = create_access_token("u1", "admin@example.com")

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": access_token},
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_invalid_token(self) -> None:
        settings = _auth_settings()
        mock_redis = _mock_redis()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            from src.api.auth.jwt_handler import create_access_token

            access_token = create_access_token("u1", "admin@example.com")

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": "garbage-token"},
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_without_auth_returns_401(self) -> None:
        """Refresh endpoint requires a valid Bearer token via the middleware."""
        settings = _auth_settings()
        with patch("src.api.middleware.auth.get_settings", return_value=settings):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": "some-token"},
                )
        assert response.status_code == 401


class TestLogoutRoute:
    """Tests for POST /api/v1/auth/logout."""

    @pytest.mark.asyncio
    async def test_logout_success(self) -> None:
        settings = _auth_settings()
        mock_redis = _mock_redis()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            from src.api.auth.jwt_handler import create_access_token

            token = create_access_token("u1", "admin@example.com")

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/logout",
                    headers={"Authorization": f"Bearer {token}"},
                )
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Logged out successfully"
        mock_redis.setex.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_logout_without_token_returns_401(self) -> None:
        settings = _auth_settings()
        with patch("src.api.middleware.auth.get_settings", return_value=settings):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post("/api/v1/auth/logout")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_logout_with_invalid_token_returns_401(self) -> None:
        settings = _auth_settings()
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/logout",
                    headers={"Authorization": "Bearer garbage-token"},
                )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_logout_blacklisted_token_returns_401(self) -> None:
        """A token that's already been logged out should return 401."""
        settings = _auth_settings()
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=1)  # blacklisted
        with (
            patch("src.api.middleware.auth.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            from src.api.auth.jwt_handler import create_access_token

            token = create_access_token("u1", "admin@example.com")

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/auth/logout",
                    headers={"Authorization": f"Bearer {token}"},
                )
        assert response.status_code == 401
