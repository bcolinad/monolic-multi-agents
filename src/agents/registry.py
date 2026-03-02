"""AgentRegistry — centralized agent discovery and statistics.

Singleton registry that stores compiled agent graphs alongside their
metadata and runtime stats.  Thread-safe via a lock.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

import structlog

from src.agents.base import AgentMetadata, AgentStats

logger = structlog.get_logger(__name__)


@dataclass
class RegisteredAgent:
    """An agent registered in the registry."""

    metadata: AgentMetadata
    graph: Any  # CompiledStateGraph
    stats: AgentStats = field(default_factory=AgentStats)


class AgentRegistry:
    """Singleton registry for multi-agent system.

    Usage::

        registry = AgentRegistry()
        registry.register(metadata, compiled_graph)
        agent = registry.get("brain")
    """

    _instance: AgentRegistry | None = None
    _lock: threading.Lock = threading.Lock()
    _agents: dict[str, RegisteredAgent]
    _agents_lock: threading.Lock

    def __new__(cls) -> AgentRegistry:
        with cls._lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance._agents = {}
                instance._agents_lock = threading.Lock()
                cls._instance = instance
            return cls._instance

    def register(self, metadata: AgentMetadata, graph: Any) -> None:
        """Register an agent with its compiled graph.

        Args:
            metadata: Agent metadata (name, description, model_id, version).
            graph: Compiled LangGraph StateGraph.
        """
        with self._agents_lock:
            self._agents[metadata.name] = RegisteredAgent(
                metadata=metadata,
                graph=graph,
            )
        logger.info(
            "agent_registered",
            name=metadata.name,
            version=metadata.version,
        )

    def get(self, name: str) -> RegisteredAgent | None:
        """Get a registered agent by name.

        Args:
            name: Agent name.

        Returns:
            RegisteredAgent or None if not found.
        """
        with self._agents_lock:
            return self._agents.get(name)

    def list_active(self) -> list[dict[str, Any]]:
        """List all registered agents with their stats.

        Returns:
            List of dicts with agent info suitable for the API.
        """
        with self._agents_lock:
            result: list[dict[str, Any]] = []
            for agent in self._agents.values():
                result.append(
                    {
                        "name": agent.metadata.name,
                        "description": agent.metadata.description,
                        "model_id": agent.metadata.model_id,
                        "version": agent.metadata.version,
                        "invocation_count": agent.stats.invocation_count,
                        "avg_duration_ms": agent.stats.avg_duration_ms,
                        "total_estimated_cost": agent.stats.total_estimated_cost,
                    }
                )
            return result

    def record_invocation(
        self,
        name: str,
        duration_ms: int,
        estimated_cost: float = 0.0,
    ) -> None:
        """Record an invocation for an agent.

        Args:
            name: Agent name.
            duration_ms: Duration in milliseconds.
            estimated_cost: Estimated cost in USD.
        """
        with self._agents_lock:
            agent = self._agents.get(name)
            if agent is None:
                logger.warning("record_invocation_unknown_agent", name=name)
                return
            agent.stats.invocation_count += 1
            agent.stats.total_duration_ms += duration_ms
            agent.stats.total_estimated_cost += estimated_cost

    @classmethod
    def reset(cls) -> None:
        """Reset the singleton for testing."""
        with cls._lock:
            if cls._instance is not None:
                cls._instance._agents = {}
            cls._instance = None
