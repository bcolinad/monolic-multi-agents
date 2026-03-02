"""Unit tests for multi-agent API endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.agents.base import AgentMetadata
from src.agents.registry import AgentRegistry
from src.api.auth.dependencies import get_current_user
from src.app import app

_MOCK_USER: dict[str, Any] = {"user_id": "test-user", "email": "test@example.com"}


@pytest.fixture(autouse=True)
def _reset_registry() -> None:
    AgentRegistry.reset()


@pytest.fixture
async def auth_client() -> AsyncIterator[AsyncClient]:
    """Provide an AsyncClient with auth dependency overridden."""

    async def _fake_user() -> dict[str, Any]:
        return _MOCK_USER

    app.dependency_overrides[get_current_user] = _fake_user
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": "Bearer fake-token"},
    ) as client:
        yield client
    app.dependency_overrides.pop(get_current_user, None)


def _register_mock_agents() -> None:
    """Register mock agents for testing."""
    registry = AgentRegistry()

    mock_supervisor = MagicMock()
    mock_supervisor.ainvoke = AsyncMock(
        return_value={
            "brain_result": {
                "summary": "Test summary",
                "key_findings": ["Finding 1"],
                "temporal_changes": [],
                "confidence": 0.85,
                "sources": [],
                "topic": "test",
            },
            "voice_result": {
                "slack_delivered": False,
                "email_delivered": False,
                "slack_detail": "",
                "email_detail": "",
            },
            "agent_logs": [
                {
                    "log_id": "log-1",
                    "agent_name": "brain",
                    "created_at": "2026-03-01T00:00:00Z",
                    "duration_ms": 1500,
                    "estimated_cost": "0.05",
                    "input_tokens": 100,
                    "output_tokens": 50,
                    "status": "success",
                }
            ],
            "routed_agents": ["brain", "voice"],
            "routing_decision": (
                "Intent classified as 'research_and_delivery'. "
                "Routing to Voice agent for delivery."
            ),
            "intent": "research_and_delivery",
            "clarification_needed": "",
            "error": None,
        }
    )
    registry.register(
        AgentMetadata(name="supervisor", description="Orchestrator"),
        mock_supervisor,
    )

    mock_brain = MagicMock()
    registry.register(
        AgentMetadata(name="brain", description="Research agent"),
        mock_brain,
    )

    mock_voice = MagicMock()
    mock_voice.ainvoke = AsyncMock(
        return_value={
            "slack_delivered": False,
            "email_delivered": False,
            "slack_delivery_detail": "MCP not configured",
            "email_delivery_detail": "MCP not configured",
        }
    )
    registry.register(
        AgentMetadata(name="voice", description="Delivery agent"),
        mock_voice,
    )


class TestListActiveAgents:
    """Tests for GET /api/v1/agents/active."""

    @pytest.mark.asyncio
    async def test_list_empty(self, auth_client: AsyncClient) -> None:
        resp = await auth_client.get("/api/v1/agents/active")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 0

    @pytest.mark.asyncio
    async def test_list_with_agents(self, auth_client: AsyncClient) -> None:
        _register_mock_agents()
        resp = await auth_client.get("/api/v1/agents/active")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 3
        names = {a["name"] for a in data["agents"]}
        assert "brain" in names
        assert "voice" in names
        assert "supervisor" in names


class TestRunSupervisor:
    """Tests for POST /api/v1/agents/supervisor."""

    @pytest.mark.asyncio
    async def test_supervisor_not_registered(self, auth_client: AsyncClient) -> None:
        with patch("src.api.routes.agents.save_session_metadata", new_callable=AsyncMock):
            resp = await auth_client.post(
                "/api/v1/agents/supervisor",
                json={
                    "query": "test query",
                    "llm_client_model_id": "test-model",
                },
            )
        assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_supervisor_success(self, auth_client: AsyncClient) -> None:
        _register_mock_agents()

        with (
            patch("src.api.routes.agents.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.agents.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.agents.save_session_result", new_callable=AsyncMock),
            patch("src.api.routes.agents.update_session_routing", new_callable=AsyncMock) as mock_routing,
        ):
            resp = await auth_client.post(
                "/api/v1/agents/supervisor",
                json={
                    "query": "test query",
                    "llm_client_model_id": "test-model",
                },
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"] == "Test summary"
        assert data["routed_agents"] == ["brain", "voice"]
        assert data["status"] == "completed"
        assert data["intent"] == "research_and_delivery"
        assert len(data["agent_logs"]) == 1
        mock_routing.assert_called_once()
        call_args = mock_routing.call_args
        assert call_args[0][1] == "research_and_delivery"
        assert call_args[0][2] == ["brain", "voice"]

    @pytest.mark.asyncio
    async def test_supervisor_clarification_needed(self, auth_client: AsyncClient) -> None:
        registry = AgentRegistry()
        mock_supervisor = MagicMock()
        mock_supervisor.ainvoke = AsyncMock(
            return_value={
                "brain_result": {},
                "voice_result": {},
                "agent_logs": [],
                "routed_agents": [],
                "routing_decision": "Clarification needed",
                "intent": "clarification_needed",
                "clarification_needed": "Please provide an email address or Slack channel.",
                "error": None,
            }
        )
        registry.register(
            AgentMetadata(name="supervisor", description="Orchestrator"),
            mock_supervisor,
        )

        with (
            patch("src.api.routes.agents.save_session_metadata", new_callable=AsyncMock),
            patch("src.api.routes.agents.update_session_status", new_callable=AsyncMock),
            patch("src.api.routes.agents.update_session_routing", new_callable=AsyncMock),
        ):
            resp = await auth_client.post(
                "/api/v1/agents/supervisor",
                json={
                    "query": "Send the report",
                    "llm_client_model_id": "test-model",
                },
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "clarification_needed"
        assert data["intent"] == "clarification_needed"
        assert "email" in data["clarification_needed"].lower()


class TestRunVoice:
    """Tests for POST /api/v1/agents/voice."""

    @pytest.mark.asyncio
    async def test_voice_not_registered(self, auth_client: AsyncClient) -> None:
        resp = await auth_client.post(
            "/api/v1/agents/voice",
            json={
                "session_id": "test-session",
                "query": "test query",
                "llm_client_model_id": "test-model",
                "analysis_result": {"summary": "test"},
            },
        )
        assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_voice_success(self, auth_client: AsyncClient) -> None:
        _register_mock_agents()

        with patch("src.api.routes.agents.log_agent_execution", new_callable=AsyncMock) as mock_log:
            mock_log.return_value = {
                "log_id": "log-1",
                "agent_name": "voice",
                "created_at": "2026-03-01T00:00:00Z",
                "duration_ms": 100,
                "status": "success",
            }
            resp = await auth_client.post(
                "/api/v1/agents/voice",
                json={
                    "session_id": "test-session",
                    "query": "test query",
                    "llm_client_model_id": "test-model",
                    "analysis_result": {"summary": "test", "topic": "test"},
                },
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"]
        assert data["delivery"] is not None
