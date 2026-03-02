"""Unit tests for deliver_email node."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from src.agents.voice.nodes.deliver_email import deliver_email


def _voice_state(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "messages": [],
        "session_id": "test-session",
        "user_id": "test-user",
        "analysis_result": {},
        "slack_message": "",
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


class TestDeliverEmail:
    """Tests for the deliver_email node."""

    @pytest.mark.asyncio
    async def test_no_body(self) -> None:
        result = await deliver_email(_voice_state(email_body=""))
        assert result["email_delivered"] is False

    @pytest.mark.asyncio
    async def test_placeholder_mcp_not_configured(self) -> None:
        result = await deliver_email(_voice_state())
        assert result["email_delivered"] is False
        assert "not configured" in result["email_delivery_detail"].lower()

    @pytest.mark.asyncio
    async def test_handles_exception(self) -> None:
        with patch(
            "src.agents.voice.nodes.deliver_email.email_send",
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(side_effect=Exception("SMTP error"))
            result = await deliver_email(_voice_state())

        assert result["email_delivered"] is False
        assert "failed" in result["email_delivery_detail"].lower()
