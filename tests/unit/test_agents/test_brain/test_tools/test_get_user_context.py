"""Unit tests for get_user_context tool."""

from __future__ import annotations

import json
from unittest.mock import patch

import fakeredis.aioredis
import pytest


class TestGetUserContext:
    """Tests for the get_user_context tool."""

    @pytest.mark.asyncio
    async def test_returns_cached_context(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should return cached user context when available."""
        from src.agents.brain.tools.get_user_context import get_user_context

        cached_data = {
            "user_id": "user-123",
            "preferences": {"language": "en", "detail_level": "high"},
            "past_queries": ["query about AI"],
        }
        await fake_redis.set("user_context:user-123", json.dumps(cached_data))

        with patch("src.agents.brain.tools.get_user_context.get_redis_client", return_value=fake_redis):
            result = await get_user_context.ainvoke({"user_id": "user-123"})

        assert result["user_id"] == "user-123"
        assert result["preferences"]["language"] == "en"
        assert len(result["past_queries"]) == 1

    @pytest.mark.asyncio
    async def test_returns_default_for_unknown_user(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should return default context for unknown users."""
        from src.agents.brain.tools.get_user_context import get_user_context

        with patch("src.agents.brain.tools.get_user_context.get_redis_client", return_value=fake_redis):
            result = await get_user_context.ainvoke({"user_id": "unknown-user"})

        assert result["user_id"] == "unknown-user"
        assert result["preferences"] == {}
        assert result["past_queries"] == []

    @pytest.mark.asyncio
    async def test_handles_redis_error_gracefully(self) -> None:
        """Should return default context when Redis is unreachable."""
        from src.agents.brain.tools.get_user_context import get_user_context

        bad_redis = fakeredis.aioredis.FakeRedis(connected=False)

        with patch("src.agents.brain.tools.get_user_context.get_redis_client", return_value=bad_redis):
            result = await get_user_context.ainvoke({"user_id": "user-456"})

        assert result["user_id"] == "user-456"
        assert result["preferences"] == {}
