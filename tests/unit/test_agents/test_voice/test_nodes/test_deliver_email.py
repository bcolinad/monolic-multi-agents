"""Unit tests for deliver_email node."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.voice.nodes.deliver_email import deliver_email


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
        "slack_message": "",
        "slack_blocks": [],
        "email_body": "<p>Test email</p>",
        "email_subject": "Test Subject",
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
    settings.email_mcp_enabled = overrides.get("email_mcp_enabled", False)
    settings.email_smtp_host = overrides.get("email_smtp_host", "")
    settings.email_smtp_port = overrides.get("email_smtp_port", 587)
    settings.email_smtp_user = overrides.get("email_smtp_user", "")
    settings.email_smtp_password = overrides.get("email_smtp_password", "")
    settings.email_from_address = overrides.get("email_from_address", "")
    return settings


class TestDeliverEmail:
    """Tests for the deliver_email node."""

    @pytest.mark.asyncio
    async def test_no_body(self) -> None:
        result = await deliver_email(_voice_state(email_body=""))
        assert result["email_delivered"] is False

    @pytest.mark.asyncio
    async def test_not_enabled(self) -> None:
        with patch(
            "src.config.get_settings",
            return_value=_mock_settings(email_mcp_enabled=False),
        ):
            result = await deliver_email(_voice_state())
        assert result["email_delivered"] is False
        assert "not enabled" in result["email_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_not_configured(self) -> None:
        with patch(
            "src.config.get_settings",
            return_value=_mock_settings(email_mcp_enabled=True, email_smtp_host=""),
        ):
            result = await deliver_email(_voice_state())
        assert result["email_delivered"] is False
        assert "not configured" in result["email_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_successful_delivery(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_email.email_send",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Email sent to test@example.com")
            result = await deliver_email(_voice_state())

        assert result["email_delivered"] is True
        assert "Email sent" in result["email_delivery_detail"]

    @pytest.mark.asyncio
    async def test_delivery_failure(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_email.email_send",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value="Email delivery failed: SMTP timeout")
            result = await deliver_email(_voice_state())

        assert result["email_delivered"] is False
        assert "delivery failed" in result["email_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_handles_exception(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_email.email_send",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(side_effect=Exception("SMTP error"))
            result = await deliver_email(_voice_state())

        assert result["email_delivered"] is False
        assert "failed" in result["email_delivery_detail"].lower()
