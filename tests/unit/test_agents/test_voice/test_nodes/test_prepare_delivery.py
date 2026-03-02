"""Unit tests for prepare_delivery node."""

from __future__ import annotations

from typing import Any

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
        "slack_blocks": [],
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
        assert result["slack_blocks"] == []
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_formats_deterministically(self) -> None:
        analysis = {
            "topic": "quantum computing",
            "summary": "Test summary",
            "key_findings": ["Finding 1"],
            "confidence": 0.85,
            "sources": [],
            "temporal_changes": [],
        }

        result = await prepare_delivery(_voice_state(analysis))

        assert "quantum computing" in result["slack_message"]
        assert isinstance(result["slack_blocks"], list)
        assert len(result["slack_blocks"]) > 0
        assert result["slack_blocks"][0]["type"] == "header"
        assert "<!DOCTYPE html>" in result["email_body"]
        assert "quantum computing" in result["email_subject"]
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_slack_blocks_contain_findings(self) -> None:
        analysis = {
            "topic": "AI Trends",
            "summary": "AI is evolving.",
            "key_findings": ["LLMs are growing", "Agents are emerging"],
            "confidence": 0.9,
            "sources": [],
            "temporal_changes": [],
        }

        result = await prepare_delivery(_voice_state(analysis))

        blocks_text = str(result["slack_blocks"])
        assert "LLMs are growing" in blocks_text
        assert "Agents are emerging" in blocks_text

    @pytest.mark.asyncio
    async def test_email_body_contains_summary(self) -> None:
        analysis = {
            "topic": "test topic",
            "summary": "Test summary content here",
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }

        result = await prepare_delivery(_voice_state(analysis))

        assert "Test summary content here" in result["email_body"]
        assert result["email_subject"] == "Research Analysis: test topic"

    @pytest.mark.asyncio
    async def test_empty_analysis_slack_blocks_empty(self) -> None:
        result = await prepare_delivery(_voice_state())
        assert result["slack_blocks"] == []
