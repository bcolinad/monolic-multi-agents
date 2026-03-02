"""Unit tests for confirm_delivery node."""

from __future__ import annotations

from typing import Any

import pytest

from src.agents.voice.nodes.confirm_delivery import confirm_delivery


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
        "email_body": "",
        "email_subject": "",
        "slack_delivered": True,
        "email_delivered": False,
        "slack_delivery_detail": "sent",
        "email_delivery_detail": "not configured",
        "error": None,
    }
    base.update(overrides)
    return base


class TestConfirmDelivery:
    """Tests for the confirm_delivery node."""

    @pytest.mark.asyncio
    async def test_returns_no_error(self) -> None:
        result = await confirm_delivery(_voice_state())
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_handles_partial_delivery(self) -> None:
        result = await confirm_delivery(_voice_state(slack_delivered=True, email_delivered=False))
        assert result["error"] is None
