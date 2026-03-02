"""Unit tests for VoiceState."""

from __future__ import annotations

from src.agents.voice.state import VoiceState


class TestVoiceState:
    """Tests for VoiceState TypedDict."""

    def test_voice_state_has_expected_keys(self) -> None:
        annotations = VoiceState.__annotations__
        expected = {
            "messages",
            "session_id",
            "user_id",
            "query",
            "llm_client_type",
            "llm_client_model_id",
            "llm_client_model_fallback_id",
            "user_email",
            "slack_channel",
            "analysis_result",
            "slack_message",
            "slack_blocks",
            "email_body",
            "email_subject",
            "slack_delivered",
            "email_delivered",
            "slack_delivery_detail",
            "email_delivery_detail",
            "error",
        }
        assert expected == set(annotations.keys())
