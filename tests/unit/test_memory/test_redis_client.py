"""Unit tests for Redis client integration."""

from __future__ import annotations

from unittest.mock import patch

import fakeredis.aioredis
import pytest

from src.memory.store import retrieve_user_memory, store_user_memory


class TestRedisMemoryStore:
    """Tests for the Redis-backed memory store."""

    @pytest.mark.asyncio
    async def test_store_and_retrieve_memory(self, fake_redis: fakeredis.aioredis.FakeRedis) -> None:
        """Should store and retrieve user memory via Redis."""
        with patch("src.memory.store.get_redis_client", return_value=fake_redis):
            with patch("src.memory.store.get_settings") as mock_settings:
                mock_settings.return_value.redis_cache_ttl = 3600

                await store_user_memory(
                    user_id="user-123",
                    namespace="preferences",
                    key="language",
                    value={"language": "en"},
                )

                result = await retrieve_user_memory(
                    user_id="user-123",
                    namespace="preferences",
                    key="language",
                )

        assert result is not None
        assert result["language"] == "en"

    @pytest.mark.asyncio
    async def test_retrieve_nonexistent_memory(self, fake_redis: fakeredis.aioredis.FakeRedis) -> None:
        """Should return None for missing memory."""
        with patch("src.memory.store.get_redis_client", return_value=fake_redis):
            result = await retrieve_user_memory(
                user_id="unknown",
                namespace="preferences",
                key="nonexistent",
            )

        assert result is None
