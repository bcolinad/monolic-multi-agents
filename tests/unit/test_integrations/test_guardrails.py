"""Unit tests for Bedrock Guardrails integration."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.integrations.guardrails import get_guardrail_config


class TestGetGuardrailConfig:
    """Tests for guardrail configuration retrieval."""

    def test_returns_config_when_id_set(self) -> None:
        mock_settings = MagicMock()
        mock_settings.bedrock_guardrail_id = "gr-123"
        mock_settings.bedrock_guardrail_version = "1"
        with patch("src.integrations.guardrails.get_settings", return_value=mock_settings):
            config = get_guardrail_config()
        assert config is not None
        assert config["guardrailIdentifier"] == "gr-123"
        assert config["guardrailVersion"] == "1"
        assert config["trace"] == "enabled"

    def test_returns_none_when_no_id(self) -> None:
        mock_settings = MagicMock()
        mock_settings.bedrock_guardrail_id = ""
        with patch("src.integrations.guardrails.get_settings", return_value=mock_settings):
            config = get_guardrail_config()
        assert config is None

    def test_default_version_is_draft(self) -> None:
        mock_settings = MagicMock()
        mock_settings.bedrock_guardrail_id = "gr-456"
        mock_settings.bedrock_guardrail_version = "DRAFT"
        with patch("src.integrations.guardrails.get_settings", return_value=mock_settings):
            config = get_guardrail_config()
        assert config is not None
        assert config["guardrailVersion"] == "DRAFT"
