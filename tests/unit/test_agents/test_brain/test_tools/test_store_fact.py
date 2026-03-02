"""Unit tests for store_fact tool."""

from __future__ import annotations

import json
from unittest.mock import patch

import fakeredis.aioredis
import pytest


class TestStoreFact:
    """Tests for the store_fact tool."""

    @pytest.mark.asyncio
    async def test_store_fact_success(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should store fact in sorted set and publish to stream."""
        from src.agents.brain.tools.store_fact import store_fact

        with patch("src.agents.brain.tools.store_fact.get_redis_client", return_value=fake_redis):
            with patch("src.agents.brain.tools.store_fact.get_settings") as mock_settings:
                mock_settings.return_value.redis_facts_prefix = "facts:"
                mock_settings.return_value.redis_stream_name = "fact_audit"
                result = await store_fact.ainvoke(
                    {
                        "entity": "AAPL",
                        "attribute": "market_cap",
                        "value": "3.5T",
                        "valid_from": 1700000000.0,
                        "source": "test",
                    }
                )

        assert result["status"] == "stored"
        assert result["fact"]["entity"] == "AAPL"
        assert result["fact"]["attribute"] == "market_cap"
        assert result["fact"]["value"] == "3.5T"
        assert result["fact"]["recorded_at"] is not None

        # Verify sorted set entry
        stored = await fake_redis.zrangebyscore("facts:AAPL", min=0, max=float("inf"))
        assert len(stored) == 1
        data = json.loads(stored[0])
        assert data["value"] == "3.5T"

        # Verify stream entry
        stream_data = await fake_redis.xrange("fact_audit")
        assert len(stream_data) == 1

    @pytest.mark.asyncio
    async def test_store_fact_with_supersedes(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should store fact with supersedes reference."""
        from src.agents.brain.tools.store_fact import store_fact

        with patch("src.agents.brain.tools.store_fact.get_redis_client", return_value=fake_redis):
            with patch("src.agents.brain.tools.store_fact.get_settings") as mock_settings:
                mock_settings.return_value.redis_facts_prefix = "facts:"
                mock_settings.return_value.redis_stream_name = "fact_audit"
                result = await store_fact.ainvoke(
                    {
                        "entity": "AAPL",
                        "attribute": "price",
                        "value": "200",
                        "valid_from": 1700000000.0,
                        "supersedes": "old-fact-id",
                    }
                )

        assert result["fact"]["supersedes"] == "old-fact-id"

    @pytest.mark.asyncio
    async def test_store_fact_bitemporal_metadata(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should include bi-temporal metadata (valid_from/to, recorded_at)."""
        from src.agents.brain.tools.store_fact import store_fact

        with patch("src.agents.brain.tools.store_fact.get_redis_client", return_value=fake_redis):
            with patch("src.agents.brain.tools.store_fact.get_settings") as mock_settings:
                mock_settings.return_value.redis_facts_prefix = "facts:"
                mock_settings.return_value.redis_stream_name = "fact_audit"
                result = await store_fact.ainvoke(
                    {
                        "entity": "GPT",
                        "attribute": "version",
                        "value": "5",
                        "valid_from": 1700000000.0,
                        "valid_to": 1710000000.0,
                    }
                )

        fact = result["fact"]
        assert fact["valid_from"] == 1700000000.0
        assert fact["valid_to"] == 1710000000.0
        assert fact["recorded_at"] is not None
