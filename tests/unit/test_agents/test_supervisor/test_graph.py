"""Unit tests for Supervisor agent graph."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.base import AgentMetadata
from src.agents.registry import AgentRegistry
from src.agents.supervisor.graph import _route, build_supervisor_graph, invoke_brain, invoke_voice


@pytest.fixture(autouse=True)
def _reset_registry() -> None:
    AgentRegistry.reset()


def _supervisor_state(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "messages": [],
        "query": "What is quantum computing?",
        "user_id": "user-1",
        "session_id": "sess-1",
        "llm_client_type": "bedrock",
        "llm_client_model_id": "test-model",
        "llm_client_model_fallback_id": None,
        "max_iterations": 3,
        "deliver": True,
        "brain_result": {},
        "voice_result": {},
        "agent_logs": [],
        "routed_agents": [],
        "routing_decision": "",
        "current_agent": "brain",
        "error": None,
    }
    base.update(overrides)
    return base


class TestRoute:
    """Tests for deterministic routing."""

    def test_route_to_voice(self) -> None:
        state = _supervisor_state(current_agent="voice")
        assert _route(state) == "invoke_voice"

    def test_route_to_finalize_when_done(self) -> None:
        state = _supervisor_state(current_agent="done")
        assert _route(state) == "finalize"

    def test_route_to_finalize_on_error(self) -> None:
        state = _supervisor_state(current_agent="voice", error="something failed")
        assert _route(state) == "finalize"

    def test_route_to_finalize_default(self) -> None:
        state = _supervisor_state(current_agent="brain")
        assert _route(state) == "finalize"


class TestInvokeBrain:
    """Tests for the invoke_brain node."""

    @pytest.mark.asyncio
    async def test_brain_not_registered(self) -> None:
        result = await invoke_brain(_supervisor_state())
        assert result["error"] == "Brain agent not registered"
        assert result["current_agent"] == "done"

    @pytest.mark.asyncio
    async def test_brain_success(self) -> None:
        registry = AgentRegistry()
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(
            return_value={
                "result": {"summary": "Test", "confidence": 0.8},
                "error": None,
            }
        )
        registry.register(
            AgentMetadata(name="brain", description="test"),
            mock_graph,
        )

        with patch("src.agents.supervisor.graph.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {"log_id": "log-1", "agent_name": "brain"}
            result = await invoke_brain(_supervisor_state())

        assert result["brain_result"]["summary"] == "Test"
        assert result["current_agent"] == "voice"
        assert result["routed_agents"] == ["brain"]
        assert "Voice agent" in result["routing_decision"]
        assert "deliver=True" in result["routing_decision"]
        assert len(result["agent_logs"]) == 1

    @pytest.mark.asyncio
    async def test_brain_with_deliver_false(self) -> None:
        registry = AgentRegistry()
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value={"result": {"summary": "Test"}, "error": None})
        registry.register(
            AgentMetadata(name="brain", description="test"),
            mock_graph,
        )

        with patch("src.agents.supervisor.graph.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {"log_id": "log-1", "agent_name": "brain"}
            result = await invoke_brain(_supervisor_state(deliver=False))

        assert result["current_agent"] == "done"
        assert result["routed_agents"] == ["brain"]
        assert "deliver=False" in result["routing_decision"]

    @pytest.mark.asyncio
    async def test_brain_exception(self) -> None:
        registry = AgentRegistry()
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(side_effect=Exception("LLM error"))
        registry.register(
            AgentMetadata(name="brain", description="test"),
            mock_graph,
        )

        with patch("src.agents.supervisor.graph.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {"log_id": "log-1", "agent_name": "brain"}
            result = await invoke_brain(_supervisor_state())

        assert result["error"] == "LLM error"
        assert result["current_agent"] == "done"
        assert result["routed_agents"] == ["brain"]
        assert "failed" in result["routing_decision"]


class TestInvokeVoice:
    """Tests for the invoke_voice node."""

    @pytest.mark.asyncio
    async def test_voice_not_registered(self) -> None:
        result = await invoke_voice(_supervisor_state())
        assert result["voice_result"] == {}
        assert result["current_agent"] == "done"

    @pytest.mark.asyncio
    async def test_voice_success(self) -> None:
        registry = AgentRegistry()
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(
            return_value={
                "slack_delivered": False,
                "email_delivered": False,
                "slack_delivery_detail": "MCP not configured",
                "email_delivery_detail": "MCP not configured",
            }
        )
        registry.register(
            AgentMetadata(name="voice", description="test"),
            mock_graph,
        )

        with patch("src.agents.supervisor.graph.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {"log_id": "log-2", "agent_name": "voice"}
            result = await invoke_voice(
                _supervisor_state(brain_result={"summary": "Test"}, routed_agents=["brain"])
            )

        assert result["current_agent"] == "done"
        assert result["routed_agents"] == ["brain", "voice"]
        assert len(result["agent_logs"]) == 1

    @pytest.mark.asyncio
    async def test_voice_receives_query(self) -> None:
        registry = AgentRegistry()
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(
            return_value={
                "slack_delivered": False,
                "email_delivered": False,
                "slack_delivery_detail": "",
                "email_delivery_detail": "",
            }
        )
        registry.register(
            AgentMetadata(name="voice", description="test"),
            mock_graph,
        )

        with patch("src.agents.supervisor.graph.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {"log_id": "log-2", "agent_name": "voice"}
            await invoke_voice(_supervisor_state(query="quantum computing"))

        call_args = mock_graph.ainvoke.call_args[0][0]
        assert call_args["query"] == "quantum computing"
        assert call_args["llm_client_type"] == "bedrock"
        assert call_args["llm_client_model_id"] == "test-model"
        assert call_args["llm_client_model_fallback_id"] is None
        assert call_args["user_email"] == ""
        assert call_args["slack_channel"] == ""


class TestBuildSupervisorGraph:
    """Tests for graph compilation."""

    def test_graph_compiles(self) -> None:
        graph = build_supervisor_graph()
        assert graph is not None
