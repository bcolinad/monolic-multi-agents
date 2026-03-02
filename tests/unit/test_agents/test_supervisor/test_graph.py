"""Unit tests for Supervisor agent graph."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.base import AgentMetadata
from src.agents.registry import AgentRegistry
from src.agents.supervisor.graph import (
    _route_after_brain,
    _route_after_classify,
    build_supervisor_graph,
    classify_intent,
    invoke_brain,
    invoke_voice,
)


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
        "intent": "",
        "extracted_email": "",
        "extracted_slack_channel": "",
        "clarification_needed": "",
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


class TestClassifyIntent:
    """Tests for the classify_intent node."""

    @pytest.mark.asyncio
    async def test_classify_research_only(self) -> None:
        mock_response = MagicMock()
        mock_response.content = '{"intent": "research_only", "email": "", "slack_channel": "", "clarification": ""}'

        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await classify_intent(_supervisor_state())

        assert result["intent"] == "research_only"
        assert result["extracted_email"] == ""
        assert result["extracted_slack_channel"] == ""
        assert result["clarification_needed"] == ""

    @pytest.mark.asyncio
    async def test_classify_research_and_delivery(self) -> None:
        mock_response = MagicMock()
        mock_response.content = (
            '{"intent": "research_and_delivery", "email": "user@example.com", '
            '"slack_channel": "#general", "clarification": ""}'
        )

        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await classify_intent(
                _supervisor_state(query="Research AI trends and send to user@example.com and #general")
            )

        assert result["intent"] == "research_and_delivery"
        assert result["extracted_email"] == "user@example.com"
        assert result["extracted_slack_channel"] == "#general"

    @pytest.mark.asyncio
    async def test_classify_delivery_only_with_email(self) -> None:
        mock_response = MagicMock()
        mock_response.content = (
            '{"intent": "delivery_only", "email": "alice@corp.com", '
            '"slack_channel": "", "clarification": ""}'
        )

        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await classify_intent(
                _supervisor_state(query="Send the report to alice@corp.com")
            )

        assert result["intent"] == "delivery_only"
        assert result["extracted_email"] == "alice@corp.com"

    @pytest.mark.asyncio
    async def test_classify_delivery_only_without_destination_becomes_clarification(self) -> None:
        mock_response = MagicMock()
        mock_response.content = (
            '{"intent": "delivery_only", "email": "", "slack_channel": "", "clarification": ""}'
        )

        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await classify_intent(
                _supervisor_state(query="Send the report")
            )

        assert result["intent"] == "clarification_needed"
        assert "email address" in result["clarification_needed"].lower()

    @pytest.mark.asyncio
    async def test_classify_clarification_needed(self) -> None:
        mock_response = MagicMock()
        mock_response.content = (
            '{"intent": "clarification_needed", "email": "", "slack_channel": "", '
            '"clarification": "No recipient specified"}'
        )

        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await classify_intent(_supervisor_state(query="Send the report"))

        assert result["intent"] == "clarification_needed"
        assert result["clarification_needed"] == "No recipient specified"

    @pytest.mark.asyncio
    async def test_classify_invalid_intent_defaults_to_research_only(self) -> None:
        mock_response = MagicMock()
        mock_response.content = '{"intent": "invalid_intent", "email": "", "slack_channel": "", "clarification": ""}'

        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await classify_intent(_supervisor_state())

        assert result["intent"] == "research_only"

    @pytest.mark.asyncio
    async def test_classify_llm_failure_defaults_to_research_only(self) -> None:
        with patch(
            "src.agents.supervisor.graph.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            side_effect=Exception("LLM error"),
        ):
            result = await classify_intent(_supervisor_state())

        assert result["intent"] == "research_only"
        assert "defaulting to research_only" in result["routing_decision"]


class TestRouteAfterClassify:
    """Tests for routing after intent classification."""

    def test_route_research_only(self) -> None:
        state = _supervisor_state(intent="research_only")
        assert _route_after_classify(state) == "invoke_brain"

    def test_route_research_and_delivery(self) -> None:
        state = _supervisor_state(intent="research_and_delivery")
        assert _route_after_classify(state) == "invoke_brain"

    def test_route_delivery_only_with_email(self) -> None:
        state = _supervisor_state(intent="delivery_only", extracted_email="a@b.com")
        assert _route_after_classify(state) == "invoke_voice"

    def test_route_delivery_only_with_channel(self) -> None:
        state = _supervisor_state(intent="delivery_only", extracted_slack_channel="#general")
        assert _route_after_classify(state) == "invoke_voice"

    def test_route_delivery_only_without_destination(self) -> None:
        state = _supervisor_state(intent="delivery_only")
        assert _route_after_classify(state) == "finalize"

    def test_route_clarification_needed(self) -> None:
        state = _supervisor_state(intent="clarification_needed")
        assert _route_after_classify(state) == "finalize"


class TestRouteAfterBrain:
    """Tests for routing after brain execution."""

    def test_route_to_voice(self) -> None:
        state = _supervisor_state(current_agent="voice")
        assert _route_after_brain(state) == "invoke_voice"

    def test_route_to_finalize_when_done(self) -> None:
        state = _supervisor_state(current_agent="done")
        assert _route_after_brain(state) == "finalize"

    def test_route_to_finalize_on_error(self) -> None:
        state = _supervisor_state(current_agent="voice", error="something failed")
        assert _route_after_brain(state) == "finalize"

    def test_route_to_finalize_default(self) -> None:
        state = _supervisor_state(current_agent="brain")
        assert _route_after_brain(state) == "finalize"


class TestInvokeBrain:
    """Tests for the invoke_brain node."""

    @pytest.mark.asyncio
    async def test_brain_not_registered(self) -> None:
        result = await invoke_brain(_supervisor_state())
        assert result["error"] == "Brain agent not registered"
        assert result["current_agent"] == "done"

    @pytest.mark.asyncio
    async def test_brain_success_research_and_delivery(self) -> None:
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
            result = await invoke_brain(_supervisor_state(intent="research_and_delivery"))

        assert result["brain_result"]["summary"] == "Test"
        assert result["current_agent"] == "voice"
        assert result["routed_agents"] == ["brain"]
        assert "research_and_delivery" in result["routing_decision"]
        assert len(result["agent_logs"]) == 1

    @pytest.mark.asyncio
    async def test_brain_success_research_only(self) -> None:
        registry = AgentRegistry()
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value={"result": {"summary": "Test"}, "error": None})
        registry.register(
            AgentMetadata(name="brain", description="test"),
            mock_graph,
        )

        with patch("src.agents.supervisor.graph.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {"log_id": "log-1", "agent_name": "brain"}
            result = await invoke_brain(_supervisor_state(intent="research_only"))

        assert result["current_agent"] == "done"
        assert result["routed_agents"] == ["brain"]
        assert "research_only" in result["routing_decision"]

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
    async def test_voice_receives_extracted_details(self) -> None:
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
            await invoke_voice(
                _supervisor_state(
                    query="Send report to user@example.com and #research",
                    extracted_email="user@example.com",
                    extracted_slack_channel="#research",
                )
            )

        call_args = mock_graph.ainvoke.call_args[0][0]
        assert call_args["query"] == "Send report to user@example.com and #research"
        assert call_args["user_email"] == "user@example.com"
        assert call_args["slack_channel"] == "#research"
        assert call_args["slack_blocks"] == []
        assert call_args["llm_client_type"] == "bedrock"
        assert call_args["llm_client_model_id"] == "test-model"


class TestBuildSupervisorGraph:
    """Tests for graph compilation."""

    def test_graph_compiles(self) -> None:
        graph = build_supervisor_graph()
        assert graph is not None
