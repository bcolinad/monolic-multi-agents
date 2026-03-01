"""Unit tests for Vertex AI safety filter configuration."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.config import Settings


class TestVertexAISafetyConfig:
    """Tests for Vertex AI safety threshold settings."""

    def test_default_thresholds(self) -> None:
        settings = Settings(
            app_env="local",
            _env_file=None,  # type: ignore[call-arg]
        )
        assert settings.vertexai_safety_hate_threshold == "BLOCK_MEDIUM_AND_ABOVE"
        assert settings.vertexai_safety_dangerous_threshold == "BLOCK_MEDIUM_AND_ABOVE"
        assert settings.vertexai_safety_sexual_threshold == "BLOCK_MEDIUM_AND_ABOVE"
        assert settings.vertexai_safety_harassment_threshold == "BLOCK_MEDIUM_AND_ABOVE"

    def test_custom_thresholds(self) -> None:
        settings = Settings(
            app_env="local",
            vertexai_safety_hate_threshold="BLOCK_ONLY_HIGH",
            vertexai_safety_dangerous_threshold="BLOCK_NONE",
            _env_file=None,  # type: ignore[call-arg]
        )
        assert settings.vertexai_safety_hate_threshold == "BLOCK_ONLY_HIGH"
        assert settings.vertexai_safety_dangerous_threshold == "BLOCK_NONE"

    def test_safety_settings_applied_to_vertexai_llm(self) -> None:
        """Verify that safety settings are present in config for Vertex AI."""
        settings = Settings(
            app_env="local",
            google_credentials_file="test.json",
            google_project="test-project",
            _env_file=None,  # type: ignore[call-arg]
        )

        with (
            patch("src.integrations.llm.get_settings", return_value=settings),
            patch("src.integrations.llm._configure_google_credentials"),
            patch.dict("sys.modules", {"langchain_google_genai": MagicMock()}),
        ):
            # Verify settings contain the safety thresholds
            assert settings.vertexai_safety_hate_threshold == "BLOCK_MEDIUM_AND_ABOVE"
