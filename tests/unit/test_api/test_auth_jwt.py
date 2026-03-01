"""Unit tests for JWT token creation, decoding, and blacklist."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, patch

import jwt as pyjwt
import pytest

from src.api.auth.jwt_handler import (
    blacklist_token,
    create_access_token,
    create_refresh_token,
    decode_token,
    is_token_blacklisted,
)
from src.config import Settings
from src.core.exceptions import AuthenticationError

_JWT_SECRET = "test-secret-key-for-jwt-testing-1234"


def _jwt_settings() -> Settings:
    return Settings(
        app_env="local",
        jwt_secret_key=_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=60,
        jwt_refresh_token_expire_minutes=120,
        _env_file=None,  # type: ignore[call-arg]
    )


class TestJWTTokenCreation:
    """Tests for JWT token creation."""

    def test_create_access_token(self) -> None:
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            token = create_access_token("user-1", "test@example.com")
        assert isinstance(token, str)
        payload = pyjwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
        assert payload["sub"] == "user-1"
        assert payload["email"] == "test@example.com"
        assert payload["type"] == "access"

    def test_create_refresh_token(self) -> None:
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            token = create_refresh_token("user-1", "test@example.com")
        payload = pyjwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
        assert payload["type"] == "refresh"

    def test_access_token_has_expiry(self) -> None:
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            token = create_access_token("user-1", "a@b.com")
        payload = pyjwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
        assert "exp" in payload
        assert payload["exp"] > time.time()

    def test_access_token_has_jti(self) -> None:
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            token = create_access_token("user-1", "a@b.com")
        payload = pyjwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
        assert "jti" in payload
        assert isinstance(payload["jti"], str)
        assert len(payload["jti"]) == 32  # uuid4().hex length

    def test_refresh_token_has_jti(self) -> None:
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            token = create_refresh_token("user-1", "a@b.com")
        payload = pyjwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
        assert "jti" in payload
        assert isinstance(payload["jti"], str)

    def test_jti_is_unique_per_token(self) -> None:
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            token1 = create_access_token("user-1", "a@b.com")
            token2 = create_access_token("user-1", "a@b.com")
        p1 = pyjwt.decode(token1, _JWT_SECRET, algorithms=["HS256"])
        p2 = pyjwt.decode(token2, _JWT_SECRET, algorithms=["HS256"])
        assert p1["jti"] != p2["jti"]


class TestJWTTokenDecoding:
    """Tests for JWT token decoding."""

    @pytest.mark.asyncio
    async def test_decode_valid_token(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=0)
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            token = create_access_token("user-1", "test@example.com")
            payload = await decode_token(token)
        assert payload["sub"] == "user-1"

    @pytest.mark.asyncio
    async def test_decode_expired_token(self) -> None:
        expired = pyjwt.encode(
            {"sub": "user-1", "exp": time.time() - 100},
            _JWT_SECRET,
            algorithm="HS256",
        )
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            pytest.raises(AuthenticationError, match="expired"),
        ):
            await decode_token(expired)

    @pytest.mark.asyncio
    async def test_decode_invalid_signature(self) -> None:
        token = pyjwt.encode(
            {"sub": "user-1", "exp": time.time() + 3600},
            "wrong-secret",
            algorithm="HS256",
        )
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            pytest.raises(AuthenticationError, match="Invalid token"),
        ):
            await decode_token(token)

    @pytest.mark.asyncio
    async def test_decode_malformed_token(self) -> None:
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            pytest.raises(AuthenticationError, match="Invalid token"),
        ):
            await decode_token("not.a.jwt")

    @pytest.mark.asyncio
    async def test_decode_blacklisted_token_raises(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=1)
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            token = create_access_token("user-1", "test@example.com")
            with pytest.raises(AuthenticationError, match="revoked"):
                await decode_token(token)

    @pytest.mark.asyncio
    async def test_decode_token_without_jti_skips_blacklist(self) -> None:
        """Tokens without JTI (e.g., legacy) should skip the blacklist check."""
        token = pyjwt.encode(
            {"sub": "user-1", "type": "access", "exp": time.time() + 3600},
            _JWT_SECRET,
            algorithm="HS256",
        )
        with patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()):
            payload = await decode_token(token)
        assert payload["sub"] == "user-1"


class TestTokenBlacklist:
    """Tests for blacklist_token and is_token_blacklisted."""

    @pytest.mark.asyncio
    async def test_blacklist_token_sets_redis_key(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.setex = AsyncMock()
        settings = _jwt_settings()
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=settings),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            await blacklist_token("abc123", 3600)
        mock_redis.setex.assert_awaited_once_with("jwt_blacklist:abc123", 3600, "1")

    @pytest.mark.asyncio
    async def test_blacklist_token_skips_zero_ttl(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.setex = AsyncMock()
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            await blacklist_token("abc123", 0)
        mock_redis.setex.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_blacklist_token_skips_negative_ttl(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.setex = AsyncMock()
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            await blacklist_token("abc123", -100)
        mock_redis.setex.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_is_token_blacklisted_true(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=1)
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            result = await is_token_blacklisted("abc123")
        assert result is True

    @pytest.mark.asyncio
    async def test_is_token_blacklisted_false(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=0)
        with (
            patch("src.api.auth.jwt_handler.get_settings", return_value=_jwt_settings()),
            patch("src.api.auth.jwt_handler.get_redis_client", return_value=mock_redis),
        ):
            result = await is_token_blacklisted("nonexistent")
        assert result is False
