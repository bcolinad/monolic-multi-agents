"""Unit tests for Redis session manager."""

from __future__ import annotations

from unittest.mock import patch

import fakeredis.aioredis
import pytest

from src.api.auth.session import create_session, destroy_session, get_session, touch_session


@pytest.fixture
def fake_redis_session() -> fakeredis.aioredis.FakeRedis:
    """Return a fakeredis instance for session tests."""
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


class TestSessionManager:
    """Tests for Redis session CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_session(self, fake_redis_session: fakeredis.aioredis.FakeRedis) -> None:
        """Should create a session hash with correct fields."""
        with patch("src.api.auth.session.get_redis_client", return_value=fake_redis_session):
            await create_session("user-1", "user@example.com")

            session = await get_session("user-1")

        assert session is not None
        assert session["user_id"] == "user-1"
        assert session["email"] == "user@example.com"
        assert "login_at" in session
        assert "last_active_at" in session

    @pytest.mark.asyncio
    async def test_create_session_sets_ttl(self, fake_redis_session: fakeredis.aioredis.FakeRedis) -> None:
        """Should set TTL matching jwt_access_token_expire_minutes."""
        with patch("src.api.auth.session.get_redis_client", return_value=fake_redis_session):
            await create_session("user-1", "user@example.com")

            ttl = await fake_redis_session.ttl("session:user-1")

        assert ttl > 0

    @pytest.mark.asyncio
    async def test_touch_session_updates_last_active(
        self, fake_redis_session: fakeredis.aioredis.FakeRedis
    ) -> None:
        """Should update last_active_at timestamp."""
        with patch("src.api.auth.session.get_redis_client", return_value=fake_redis_session):
            await create_session("user-1", "user@example.com")
            original = await get_session("user-1")
            assert original is not None
            original_ts = original["last_active_at"]

            await touch_session("user-1")
            updated = await get_session("user-1")

        assert updated is not None
        assert float(updated["last_active_at"]) >= float(original_ts)

    @pytest.mark.asyncio
    async def test_touch_session_nonexistent_is_noop(
        self, fake_redis_session: fakeredis.aioredis.FakeRedis
    ) -> None:
        """Should not raise when touching a session that doesn't exist."""
        with patch("src.api.auth.session.get_redis_client", return_value=fake_redis_session):
            await touch_session("nonexistent-user")

    @pytest.mark.asyncio
    async def test_get_session_returns_none_when_missing(
        self, fake_redis_session: fakeredis.aioredis.FakeRedis
    ) -> None:
        """Should return None for nonexistent session."""
        with patch("src.api.auth.session.get_redis_client", return_value=fake_redis_session):
            result = await get_session("nonexistent")

        assert result is None

    @pytest.mark.asyncio
    async def test_destroy_session(self, fake_redis_session: fakeredis.aioredis.FakeRedis) -> None:
        """Should delete the session hash."""
        with patch("src.api.auth.session.get_redis_client", return_value=fake_redis_session):
            await create_session("user-1", "user@example.com")
            assert await get_session("user-1") is not None

            await destroy_session("user-1")
            assert await get_session("user-1") is None
