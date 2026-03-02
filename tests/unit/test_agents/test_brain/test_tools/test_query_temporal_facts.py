"""Unit tests for query_temporal_facts tool."""

from __future__ import annotations

import json
from unittest.mock import patch

import fakeredis.aioredis
import pytest


class TestQueryTemporalFacts:
    """Tests for the query_temporal_facts tool."""

    @pytest.mark.asyncio
    async def test_query_facts_with_results(
        self,
        fake_redis_with_facts: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should return facts within the time range."""
        from src.agents.brain.tools.query_temporal_facts import query_temporal_facts

        with patch("src.agents.brain.tools.query_temporal_facts.get_redis_client", return_value=fake_redis_with_facts):
            with patch("src.agents.brain.tools.query_temporal_facts.get_settings") as mock_settings:
                mock_settings.return_value.redis_facts_prefix = "facts:"
                results = await query_temporal_facts.ainvoke(
                    {"entity": "AAPL", "start_timestamp": 1699000000.0, "end_timestamp": 1706000000.0}
                )
        assert len(results) == 2
        assert results[0]["entity"] == "AAPL"

    @pytest.mark.asyncio
    async def test_query_facts_empty_range(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should return empty list for no matching facts."""
        from src.agents.brain.tools.query_temporal_facts import query_temporal_facts

        with patch("src.agents.brain.tools.query_temporal_facts.get_redis_client", return_value=fake_redis):
            with patch("src.agents.brain.tools.query_temporal_facts.get_settings") as mock_settings:
                mock_settings.return_value.redis_facts_prefix = "facts:"
                results = await query_temporal_facts.ainvoke(
                    {"entity": "UNKNOWN", "start_timestamp": 0.0, "end_timestamp": 1.0}
                )
        assert results == []

    @pytest.mark.asyncio
    async def test_malformed_fact_data_skipped(
        self,
        fake_redis: fakeredis.aioredis.FakeRedis,
    ) -> None:
        """Should skip malformed fact data without crashing."""
        from src.agents.brain.tools.query_temporal_facts import query_temporal_facts

        await fake_redis.zadd("facts:TEST", {"not-valid-json": 100.0})
        await fake_redis.zadd("facts:TEST", {json.dumps({"entity": "TEST", "value": "good"}): 200.0})

        with patch("src.agents.brain.tools.query_temporal_facts.get_redis_client", return_value=fake_redis):
            with patch("src.agents.brain.tools.query_temporal_facts.get_settings") as mock_settings:
                mock_settings.return_value.redis_facts_prefix = "facts:"
                results = await query_temporal_facts.ainvoke(
                    {"entity": "TEST", "start_timestamp": 0.0, "end_timestamp": 300.0}
                )
        # Should have 1 valid result (malformed one skipped)
        assert len(results) == 1
        assert results[0]["entity"] == "TEST"
