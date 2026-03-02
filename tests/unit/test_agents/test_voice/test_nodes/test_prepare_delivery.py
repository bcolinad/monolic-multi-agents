"""Unit tests for prepare_delivery node."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agents.voice.nodes.prepare_delivery import prepare_delivery


def _voice_state(analysis_result: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "messages": [],
        "session_id": "test-session",
        "user_id": "test-user",
        "query": "test query",
        "llm_client_type": "bedrock",
        "llm_client_model_id": "test-model",
        "llm_client_model_fallback_id": None,
        "user_email": "test@example.com",
        "slack_channel": "",
        "analysis_result": analysis_result or {},
        "slack_message": "",
        "email_body": "",
        "email_subject": "",
        "slack_delivered": False,
        "email_delivered": False,
        "slack_delivery_detail": "",
        "email_delivery_detail": "",
        "error": None,
    }


class TestPrepareDelivery:
    """Tests for the prepare_delivery node."""

    @pytest.mark.asyncio
    async def test_empty_analysis_result(self) -> None:
        state = _voice_state()
        result = await prepare_delivery(state)

        assert result["slack_message"] == "No analysis result to deliver."
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_formats_with_llm(self) -> None:
        analysis = {
            "topic": "quantum computing",
            "summary": "Test summary",
            "key_findings": ["Finding 1"],
            "confidence": 0.85,
            "sources": [],
            "temporal_changes": [],
        }

        mock_response = MagicMock()
        mock_response.content = json.dumps(
            {
                "slack_message": "*Quantum Computing*\nTest summary",
                "email_body": "<h1>Quantum Computing</h1>",
                "email_subject": "Research: Quantum Computing",
            }
        )

        with patch(
            "src.agents.voice.nodes.prepare_delivery.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await prepare_delivery(_voice_state(analysis))

        assert "Quantum Computing" in result["slack_message"]
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_fallback_on_llm_failure(self) -> None:
        analysis = {
            "topic": "test topic",
            "summary": "Test summary",
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }

        with patch(
            "src.agents.voice.nodes.prepare_delivery.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            side_effect=Exception("LLM error"),
        ):
            result = await prepare_delivery(_voice_state(analysis))

        assert "Test summary" in result["slack_message"]
        assert result["error"] is None
