"""Unit tests for agent state definition."""

from __future__ import annotations

from src.agents.brain.state import AgentState


class TestAgentState:
    """Tests for the AgentState TypedDict."""

    def test_state_has_required_keys(self) -> None:
        """AgentState should define all expected keys."""
        required_keys = {
            "messages",
            "query",
            "topic",
            "user_id",
            "session_id",
            "llm_client_model_fallback_id",
            "retrieved_context",
            "temporal_facts",
            "user_context",
            "analysis",
            "result",
            "error",
            "needs_more_info",
            "iteration",
            "max_iterations",
        }
        annotations = AgentState.__annotations__
        assert required_keys.issubset(set(annotations.keys()))
