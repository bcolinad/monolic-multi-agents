"""Unit tests for deliver_slack node."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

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
        "slack_blocks": [],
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


def _mock_settings(**overrides: Any) -> MagicMock:
    """Create mock settings with sensible defaults."""
    settings = MagicMock()
    settings.slack_mcp_enabled = overrides.get("slack_mcp_enabled", False)
    settings.slack_bot_token = overrides.get("slack_bot_token", "")
    settings.slack_default_channel = overrides.get("slack_default_channel", "research-updates")
    return settings


class TestDeliverSlack:
    """Tests for the deliver_slack node."""

    @pytest.mark.asyncio
    async def test_no_message(self) -> None:
        result = await deliver_slack(_voice_state(slack_message=""))
        assert result["slack_delivered"] is False

    @pytest.mark.asyncio
    async def test_not_enabled(self) -> None:
        with patch(
            "src.config.get_settings",
            return_value=_mock_settings(slack_mcp_enabled=False),
        ):
            result = await deliver_slack(_voice_state())
        assert result["slack_delivered"] is False
        assert "not enabled" in result["slack_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_not_configured(self) -> None:
        with patch(
            "src.config.get_settings",
            return_value=_mock_settings(slack_mcp_enabled=True, slack_bot_token=""),
        ):
            result = await deliver_slack(_voice_state())
        assert result["slack_delivered"] is False
        assert "not configured" in result["slack_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_successful_delivery(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Message sent to #general (ts=123.456)")
            result = await deliver_slack(_voice_state())

        assert result["slack_delivered"] is True
        assert "Message sent" in result["slack_delivery_detail"]

    @pytest.mark.asyncio
    async def test_api_error(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Slack API error: channel_not_found")
            result = await deliver_slack(_voice_state())

        assert result["slack_delivered"] is False
        assert "api error" in result["slack_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_handles_exception(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(side_effect=Exception("Connection error"))
            result = await deliver_slack(_voice_state())

        assert result["slack_delivered"] is False
        assert "failed" in result["slack_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_uses_state_channel_over_default(self) -> None:
        """Verify the channel from state is passed to the tool."""
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Message sent to #custom (ts=1)")
            await deliver_slack(_voice_state(slack_channel="#custom"))

        call_args = mock_tool.ainvoke.call_args[0][0]
        assert call_args["channel"] == "#custom"

    @pytest.mark.asyncio
    async def test_passes_blocks_to_tool(self) -> None:
        """Verify Block Kit blocks are forwarded to the slack_send_message tool."""
        blocks = [{"type": "header", "text": {"type": "plain_text", "text": "Test"}}]
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Message sent to #test (ts=1)")
            await deliver_slack(_voice_state(slack_blocks=blocks))

        call_args = mock_tool.ainvoke.call_args[0][0]
        assert call_args["blocks"] == blocks

    @pytest.mark.asyncio
    async def test_no_blocks_omits_blocks_key(self) -> None:
        """Verify that empty blocks list does not send blocks key."""
        with patch(
            "src.agents.voice.nodes.deliver_slack.slack_send_message",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Message sent to #test (ts=1)")
            await deliver_slack(_voice_state(slack_blocks=[]))

        call_args = mock_tool.ainvoke.call_args[0][0]
        assert "blocks" not in call_args
