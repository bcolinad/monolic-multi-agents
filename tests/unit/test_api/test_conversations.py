"""Unit tests for conversation history API endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.auth.dependencies import get_current_user
from src.app import app

_MOCK_USER: dict[str, Any] = {"user_id": "test-user", "email": "test@example.com"}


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


def _mock_conversation(
    session_id: str,
    user_id: str = "test-user",
    *,
    llm_client_type: str | None = None,
    llm_client_model_id: str | None = None,
    latency_ms: int | None = None,
    result: dict[str, Any] | None = None,
    intent: str | None = None,
    routed_agents: str | None = None,
    routing_decision: str | None = None,
) -> dict[str, Any]:
    """Return a mock conversation dict."""
    item: dict[str, Any] = {
        "session_id": session_id,
        "user_id": user_id,
        "query": "Test query",
        "status": "completed",
        "created_at": "1700000000.0",
        "updated_at": "1700000001.0",
    }
    if llm_client_type is not None:
        item["llm_client_type"] = llm_client_type
    if llm_client_model_id is not None:
        item["llm_client_model_id"] = llm_client_model_id
    if latency_ms is not None:
        item["latency_ms"] = latency_ms
    if result is not None:
        item["result"] = result
    if intent is not None:
        item["intent"] = intent
    if routed_agents is not None:
        item["routed_agents"] = routed_agents
    if routing_decision is not None:
        item["routing_decision"] = routing_decision
    return item


_SAMPLE_RESULT: dict[str, Any] = {
    "summary": "Test summary",
    "key_findings": ["Finding 1"],
    "temporal_changes": [],
    "confidence": 0.85,
    "sources": [],
    "topic": "test",
    "generated_at": "2026-01-01T00:00:00",
}

_SAMPLE_COST: dict[str, Any] = {
    "session_id": "sess-1",
    "user_id": "test-user",
    "input_tokens": 500,
    "output_tokens": 200,
    "total_cost": Decimal("0.003"),
    "invocation_count": 2,
    "model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
}


class TestListConversations:
    """Tests for GET /api/v1/conversations."""

    @pytest.mark.asyncio
    async def test_list_returns_200(self, auth_client: AsyncClient) -> None:
        """Should return 200 with conversation list."""
        mock_items = [_mock_conversation("sess-1"), _mock_conversation("sess-2")]

        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        assert len(data["conversations"]) == 2

    @pytest.mark.asyncio
    async def test_list_empty(self, auth_client: AsyncClient) -> None:
        """Should return empty list when no conversations exist."""
        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=[],
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0
        assert data["conversations"] == []

    @pytest.mark.asyncio
    async def test_list_with_time_filters(self, auth_client: AsyncClient) -> None:
        """Should pass time filters to repository."""
        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=[],
        ) as mock_list:
            await auth_client.get(
                "/api/v1/conversations",
                params={"start_time": "1700000000", "end_time": "1700100000"},
            )

        mock_list.assert_called_once()
        call_kwargs = mock_list.call_args
        assert call_kwargs.kwargs["start_time"] == "1700000000"
        assert call_kwargs.kwargs["end_time"] == "1700100000"

    @pytest.mark.asyncio
    async def test_list_includes_llm_fields(self, auth_client: AsyncClient) -> None:
        """Should include llm_client_type and llm_client_model_id in list items."""
        mock_items = [
            _mock_conversation(
                "sess-1",
                llm_client_type="bedrock",
                llm_client_model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
            ),
        ]

        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        conv = response.json()["conversations"][0]
        assert conv["llm_client_type"] == "bedrock"
        assert conv["llm_client_model_id"] == "us.anthropic.claude-sonnet-4-20250514-v1:0"

    @pytest.mark.asyncio
    async def test_list_handles_legacy_sessions_without_llm_fields(self, auth_client: AsyncClient) -> None:
        """Should default llm fields to null for legacy sessions."""
        mock_items = [_mock_conversation("sess-1")]

        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        conv = response.json()["conversations"][0]
        assert conv["llm_client_type"] is None
        assert conv["llm_client_model_id"] is None

    @pytest.mark.asyncio
    async def test_list_includes_latency_ms(self, auth_client: AsyncClient) -> None:
        """Should include latency_ms when present in session data."""
        mock_items = [_mock_conversation("sess-1", latency_ms=1234)]

        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        conv = response.json()["conversations"][0]
        assert conv["latency_ms"] == 1234

    @pytest.mark.asyncio
    async def test_list_latency_ms_defaults_to_null(self, auth_client: AsyncClient) -> None:
        """Should default latency_ms to null for legacy sessions."""
        mock_items = [_mock_conversation("sess-1")]

        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        conv = response.json()["conversations"][0]
        assert conv["latency_ms"] is None

    @pytest.mark.asyncio
    async def test_list_ignores_extra_fields_from_dynamodb(self, auth_client: AsyncClient) -> None:
        """Should not break when DynamoDB item has extra keys like 'result'."""
        mock_items = [_mock_conversation("sess-1", result=_SAMPLE_RESULT)]

        with patch(
            "src.api.routes.conversations.list_user_conversations",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/conversations")

        assert response.status_code == 200
        # result should not appear in the list summary
        conv = response.json()["conversations"][0]
        assert "result" not in conv


class TestGetConversation:
    """Tests for GET /api/v1/conversations/{session_id}."""

    @pytest.mark.asyncio
    async def test_get_existing_conversation(self, auth_client: AsyncClient) -> None:
        """Should return 200 for existing conversation owned by user."""
        conv = _mock_conversation("sess-1", user_id="test-user")

        with (
            patch("src.api.routes.conversations.get_conversation", return_value=conv),
            patch("src.api.routes.conversations.get_session_cost", return_value=None),
        ):
            response = await auth_client.get("/api/v1/conversations/sess-1")

        assert response.status_code == 200
        assert response.json()["session_id"] == "sess-1"

    @pytest.mark.asyncio
    async def test_get_nonexistent_returns_404(self, auth_client: AsyncClient) -> None:
        """Should return 404 for nonexistent conversation."""
        with patch(
            "src.api.routes.conversations.get_conversation",
            return_value=None,
        ):
            response = await auth_client.get("/api/v1/conversations/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_other_users_conversation_returns_403(self, auth_client: AsyncClient) -> None:
        """Should return 403 when trying to access another user's conversation."""
        conv = _mock_conversation("sess-1", user_id="other-user")

        with patch(
            "src.api.routes.conversations.get_conversation",
            return_value=conv,
        ):
            response = await auth_client.get("/api/v1/conversations/sess-1")

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_detail_returns_result_and_cost(self, auth_client: AsyncClient) -> None:
        """Should return result, cost, and latency when available."""
        conv = _mock_conversation(
            "sess-1",
            llm_client_type="bedrock",
            llm_client_model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
            latency_ms=4567,
            result=_SAMPLE_RESULT,
        )

        with (
            patch("src.api.routes.conversations.get_conversation", return_value=conv),
            patch("src.api.routes.conversations.get_session_cost", return_value=_SAMPLE_COST),
        ):
            response = await auth_client.get("/api/v1/conversations/sess-1")

        assert response.status_code == 200
        data = response.json()
        assert data["result"]["summary"] == "Test summary"
        assert data["result"]["confidence"] == 0.85
        assert data["result"]["key_findings"] == ["Finding 1"]
        assert data["cost"]["input_tokens"] == 500
        assert data["cost"]["output_tokens"] == 200
        assert data["cost"]["total_cost"] == 0.003
        assert data["cost"]["invocation_count"] == 2
        assert data["latency_ms"] == 4567

    @pytest.mark.asyncio
    async def test_detail_includes_routing_metadata(self, auth_client: AsyncClient) -> None:
        """Should return intent, routed_agents, and routing_decision when available."""
        conv = _mock_conversation(
            "sess-1",
            intent="research_and_delivery",
            routed_agents='["brain", "voice"]',
            routing_decision="Intent classified as research_and_delivery.",
        )

        with (
            patch("src.api.routes.conversations.get_conversation", return_value=conv),
            patch("src.api.routes.conversations.get_session_cost", return_value=None),
        ):
            response = await auth_client.get("/api/v1/conversations/sess-1")

        assert response.status_code == 200
        data = response.json()
        assert data["intent"] == "research_and_delivery"
        assert data["routed_agents"] == ["brain", "voice"]
        assert data["routing_decision"] == "Intent classified as research_and_delivery."

    @pytest.mark.asyncio
    async def test_detail_routing_metadata_defaults_for_legacy(self, auth_client: AsyncClient) -> None:
        """Should default routing fields for legacy sessions without routing metadata."""
        conv = _mock_conversation("sess-1")

        with (
            patch("src.api.routes.conversations.get_conversation", return_value=conv),
            patch("src.api.routes.conversations.get_session_cost", return_value=None),
        ):
            response = await auth_client.get("/api/v1/conversations/sess-1")

        assert response.status_code == 200
        data = response.json()
        assert data["intent"] == ""
        assert data["routed_agents"] == []
        assert data["routing_decision"] == ""

    @pytest.mark.asyncio
    async def test_detail_without_result_or_cost_returns_null(self, auth_client: AsyncClient) -> None:
        """Should return null for result and cost when not available."""
        conv = _mock_conversation("sess-1")

        with (
            patch("src.api.routes.conversations.get_conversation", return_value=conv),
            patch("src.api.routes.conversations.get_session_cost", return_value=None),
        ):
            response = await auth_client.get("/api/v1/conversations/sess-1")

        assert response.status_code == 200
        data = response.json()
        assert data["result"] is None
        assert data["cost"] is None


class TestDeleteConversation:
    """Tests for DELETE /api/v1/conversations/{session_id}."""

    @pytest.mark.asyncio
    async def test_delete_own_conversation(self, auth_client: AsyncClient) -> None:
        """Should return 200 when deleting own conversation."""
        conv = _mock_conversation("sess-1", user_id="test-user")

        with (
            patch("src.api.routes.conversations.get_conversation", return_value=conv),
            patch("src.api.routes.conversations.delete_conversation", return_value=True),
        ):
            response = await auth_client.delete("/api/v1/conversations/sess-1")

        assert response.status_code == 200
        assert response.json()["session_id"] == "sess-1"

    @pytest.mark.asyncio
    async def test_delete_nonexistent_returns_404(self, auth_client: AsyncClient) -> None:
        """Should return 404 for nonexistent conversation."""
        with patch(
            "src.api.routes.conversations.get_conversation",
            return_value=None,
        ):
            response = await auth_client.delete("/api/v1/conversations/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_other_users_conversation_returns_403(self, auth_client: AsyncClient) -> None:
        """Should return 403 when trying to delete another user's conversation."""
        conv = _mock_conversation("sess-1", user_id="other-user")

        with patch(
            "src.api.routes.conversations.get_conversation",
            return_value=conv,
        ):
            response = await auth_client.delete("/api/v1/conversations/sess-1")

        assert response.status_code == 403
