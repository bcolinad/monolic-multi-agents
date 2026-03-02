"""Unit tests for SupervisorState."""

from __future__ import annotations

from src.agents.supervisor.state import SupervisorState


class TestSupervisorState:
    """Tests for SupervisorState TypedDict."""

    def test_supervisor_state_has_expected_keys(self) -> None:
        annotations = SupervisorState.__annotations__
        expected = {
            "messages",
            "query",
            "user_id",
            "session_id",
            "llm_client_type",
            "llm_client_model_id",
            "llm_client_model_fallback_id",
            "max_iterations",
            "intent",
            "extracted_email",
            "extracted_slack_channel",
            "clarification_needed",
            "brain_result",
            "voice_result",
            "agent_logs",
            "routed_agents",
            "routing_decision",
            "current_agent",
            "error",
        }
        assert expected == set(annotations.keys())
