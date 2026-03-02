"""Unit tests for deliver_slack node."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from src.agents.voice.nodes.deliver_slack import deliver_slack


def _voice_state(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "messages": [],
        "session_id": "test-session",
        "user_id": "test-user",
        "query": "test query",
        "llm_client_type": "bedrock",
        "llm_client_model_id": "test-model",
        "llm_client_model_fallback_id": None,
        "user_email": "test@example.com",
        "slack_channel": "",
        "analysis_result": {},
        "slack_message": "Test message",
        "email_body": "",
        "email_subject": "",
        "slack_delivered": False,
        "email_delivered": False,
        "slack_delivery_detail": "",
        "email_delivery_detail": "",
        "error": None,
    }
    base.update(overrides)
    return base


class TestDeliverSlack:
    """Tests for the deliver_slack node."""

    @pytest.mark.asyncio
    async def test_no_message(self) -> None:
        result = await deliver_slack(_voice_state(slack_message=""))
        assert result["slack_delivered"] is False

    @pytest.mark.asyncio
    async def test_placeholder_mcp_not_enabled(self) -> None:
        result = await deliver_slack(_voice_state())
        assert result["slack_delivered"] is False
        assert "not enabled" in result["slack_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_handles_exception(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(side_effect=Exception("Connection error"))
            result = await deliver_slack(_voice_state())

        assert result["slack_delivered"] is False
        assert "failed" in result["slack_delivery_detail"].lower()
