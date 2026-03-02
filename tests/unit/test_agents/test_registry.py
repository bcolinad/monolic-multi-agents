"""Unit tests for AgentRegistry."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.agents.base import AgentMetadata, AgentStats
from src.agents.registry import AgentRegistry


@pytest.fixture(autouse=True)
def _reset_registry() -> None:
    """Reset the registry singleton before each test."""
    AgentRegistry.reset()


class TestAgentMetadata:
    """Tests for AgentMetadata model."""

    def test_frozen(self) -> None:
        meta = AgentMetadata(name="brain", description="test")
        with pytest.raises(Exception):  # noqa: B017
            meta.name = "other"  # type: ignore[misc]

    def test_defaults(self) -> None:
        meta = AgentMetadata(name="brain", description="test")
        assert meta.model_id == "configurable"
        assert meta.version == "1.0.0"


class TestAgentStats:
    """Tests for AgentStats model."""

    def test_avg_duration_zero_invocations(self) -> None:
        stats = AgentStats()
        assert stats.avg_duration_ms == 0.0

    def test_avg_duration(self) -> None:
        stats = AgentStats(invocation_count=4, total_duration_ms=2000)
        assert stats.avg_duration_ms == 500.0


class TestAgentRegistry:
    """Tests for AgentRegistry singleton."""

    def test_singleton(self) -> None:
        r1 = AgentRegistry()
        r2 = AgentRegistry()
        assert r1 is r2

    def test_register_and_get(self) -> None:
        registry = AgentRegistry()
        meta = AgentMetadata(name="brain", description="Research agent")
        graph = MagicMock()
        registry.register(meta, graph)

        agent = registry.get("brain")
        assert agent is not None
        assert agent.metadata.name == "brain"
        assert agent.graph is graph

    def test_get_unknown(self) -> None:
        registry = AgentRegistry()
        assert registry.get("nonexistent") is None

    def test_list_active(self) -> None:
        registry = AgentRegistry()
        registry.register(
            AgentMetadata(name="brain", description="Research agent"),
            MagicMock(),
        )
        registry.register(
            AgentMetadata(name="voice", description="Delivery agent"),
            MagicMock(),
        )

        active = registry.list_active()
        assert len(active) == 2
        names = {a["name"] for a in active}
        assert names == {"brain", "voice"}

    def test_record_invocation(self) -> None:
        registry = AgentRegistry()
        registry.register(
            AgentMetadata(name="brain", description="Research agent"),
            MagicMock(),
        )

        registry.record_invocation("brain", duration_ms=1500, estimated_cost=0.05)
        registry.record_invocation("brain", duration_ms=500, estimated_cost=0.02)

        agent = registry.get("brain")
        assert agent is not None
        assert agent.stats.invocation_count == 2
        assert agent.stats.total_duration_ms == 2000
        assert agent.stats.total_estimated_cost == pytest.approx(0.07)
        assert agent.stats.avg_duration_ms == 1000.0

    def test_record_invocation_unknown_agent(self) -> None:
        registry = AgentRegistry()
        # Should not raise
        registry.record_invocation("nonexistent", duration_ms=100)

    def test_reset(self) -> None:
        registry = AgentRegistry()
        registry.register(
            AgentMetadata(name="brain", description="test"),
            MagicMock(),
        )
        AgentRegistry.reset()

        new_registry = AgentRegistry()
        assert new_registry.get("brain") is None
