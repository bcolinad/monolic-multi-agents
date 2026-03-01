"""Unit tests for application configuration."""

from __future__ import annotations

import pytest

from src.config import Settings


class TestSettings:
    """Tests for the Settings Pydantic model."""

    def test_default_settings(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Default settings should load with local defaults."""
        monkeypatch.delenv("APP_ENV", raising=False)
        monkeypatch.delenv("APP_DEBUG", raising=False)
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
        settings = Settings(_env_file=None)  # type: ignore[call-arg]
        assert settings.app_env == "local"
        assert settings.app_debug is False
        assert settings.aws_region == "us-east-1"
        assert settings.redis_url == "redis://localhost:6379/0"

    def test_is_local_property(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """is_local should return True for local env."""
        monkeypatch.delenv("APP_ENV", raising=False)
        settings = Settings(app_env="local", _env_file=None)  # type: ignore[call-arg]
        assert settings.is_local is True

    def test_is_local_false_for_production(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """is_local should return False for production env."""
        monkeypatch.delenv("APP_ENV", raising=False)
        monkeypatch.delenv("OPENSEARCH_PASSWORD", raising=False)
        settings = Settings(
            app_env="production",
            langsmith_api_key="test-key",
            api_key="secret-key",
            _env_file=None,  # type: ignore[call-arg]
        )
        assert settings.is_local is False

    def test_production_requires_langsmith_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Production env should require LANGSMITH_API_KEY."""
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
        monkeypatch.delenv("OPENSEARCH_PASSWORD", raising=False)
        with pytest.raises(ValueError, match="LANGSMITH_API_KEY"):
            Settings(
                app_env="production",
                langsmith_api_key="",
                _env_file=None,  # type: ignore[call-arg]
            )

    def test_production_with_langsmith_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Production env should work with LANGSMITH_API_KEY set."""
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
        monkeypatch.delenv("OPENSEARCH_PASSWORD", raising=False)
        settings = Settings(
            app_env="production",
            langsmith_api_key="lsv2_test_key",
            api_key="secret-key",
            _env_file=None,  # type: ignore[call-arg]
        )
        assert settings.app_env == "production"
        assert settings.langsmith_api_key == "lsv2_test_key"

    def test_production_requires_api_key_or_jwt(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Production env should require API_KEY or JWT_SECRET_KEY."""
        monkeypatch.delenv("API_KEY", raising=False)
        monkeypatch.delenv("OPENSEARCH_PASSWORD", raising=False)
        with pytest.raises(ValueError, match="API_KEY or JWT_SECRET_KEY is required in production"):
            Settings(
                app_env="production",
                langsmith_api_key="lsv2_test_key",
                api_key="",
                jwt_secret_key="",
                _env_file=None,  # type: ignore[call-arg]
            )

    def test_production_rejects_default_opensearch_password(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Production env should reject default OpenSearch password."""
        monkeypatch.delenv("OPENSEARCH_PASSWORD", raising=False)
        with pytest.raises(ValueError, match="OPENSEARCH_PASSWORD must be changed"):
            Settings(
                app_env="production",
                langsmith_api_key="lsv2_test_key",
                api_key="secret-key",
                opensearch_password="Admin123!",
                _env_file=None,  # type: ignore[call-arg]
            )

    def test_allowed_model_ids_parsing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """allowed_model_ids should parse pipe-separated string."""
        monkeypatch.delenv("ALLOWED_MODEL_IDS_RAW", raising=False)
        settings = Settings(
            allowed_model_ids_raw="model-a | model-b|model-c",
            _env_file=None,  # type: ignore[call-arg]
        )
        assert settings.allowed_model_ids == ["model-a", "model-b", "model-c"]

    def test_allowed_model_ids_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """allowed_model_ids should return empty list when unset."""
        monkeypatch.delenv("ALLOWED_MODEL_IDS_RAW", raising=False)
        settings = Settings(allowed_model_ids_raw="", _env_file=None)  # type: ignore[call-arg]
        assert settings.allowed_model_ids == []

    def test_temperature_validation(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Temperature must be between 0.0 and 1.0."""
        monkeypatch.delenv("BEDROCK_TEMPERATURE", raising=False)
        settings = Settings(bedrock_temperature=0.5, _env_file=None)  # type: ignore[call-arg]
        assert settings.bedrock_temperature == 0.5

        with pytest.raises(ValueError):
            Settings(bedrock_temperature=1.5, _env_file=None)  # type: ignore[call-arg]

        with pytest.raises(ValueError):
            Settings(bedrock_temperature=-0.1, _env_file=None)  # type: ignore[call-arg]

    def test_google_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Google Vertex AI config fields should have sensible defaults."""
        monkeypatch.delenv("GOOGLE_PROJECT", raising=False)
        monkeypatch.delenv("GOOGLE_LOCATION", raising=False)
        monkeypatch.delenv("GOOGLE_CREDENTIALS_FILE", raising=False)
        settings = Settings(_env_file=None)  # type: ignore[call-arg]
        assert settings.google_credentials_file == "google-key.json"
        assert settings.google_project == ""
        assert settings.google_location == "us-central1"
        assert settings.google_max_tokens == 4096
        assert settings.google_temperature == 0.3
        assert settings.google_thinking_budget == -1
        assert settings.google_request_timeout == 120

    def test_google_temperature_validation(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Google temperature must be between 0.0 and 1.0."""
        monkeypatch.delenv("GOOGLE_TEMPERATURE", raising=False)
        with pytest.raises(ValueError):
            Settings(google_temperature=1.5, _env_file=None)  # type: ignore[call-arg]
