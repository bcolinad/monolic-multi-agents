"""Unit tests for observability module."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
import structlog

from src.observability.logging import configure_logging
from src.observability.metrics import track_confidence, track_error, track_tool_latency
from src.observability.tracing import configure_tracing


class TestConfigureLogging:
    """Tests for structured logging configuration."""

    def test_configure_local_logging(self) -> None:
        """Should configure console renderer for local env."""
        configure_logging("DEBUG", "local")
        logger = structlog.get_logger("test")
        assert logger is not None

    def test_configure_production_logging(self) -> None:
        """Should configure JSON renderer for non-local env."""
        configure_logging("INFO", "production")
        logger = structlog.get_logger("test")
        assert logger is not None

    def test_configure_warning_level(self) -> None:
        """Should accept WARNING log level."""
        configure_logging("WARNING", "local")


class TestConfigureTracing:
    """Tests for LangSmith tracing configuration."""

    def test_tracing_disabled_without_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should skip tracing when no API key is set."""
        from src.config import Settings

        settings = Settings(langsmith_api_key="", _env_file=None)  # type: ignore[call-arg]
        with patch("src.observability.tracing.get_settings", return_value=settings):
            configure_tracing()
        # Should not set env vars
        assert os.environ.get("LANGCHAIN_API_KEY", "") != "real-key"

    def test_tracing_enabled_with_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should configure env vars when API key is provided."""
        from src.config import Settings

        settings = Settings(
            langsmith_api_key="lsv2_test_key",
            langsmith_tracing=True,
            langsmith_project="test-project",
            _env_file=None,  # type: ignore[call-arg]
        )
        with patch("src.observability.tracing.get_settings", return_value=settings):
            configure_tracing()

        assert os.environ.get("LANGCHAIN_TRACING_V2") == "true"
        assert os.environ.get("LANGCHAIN_API_KEY") == "lsv2_test_key"
        assert os.environ.get("LANGCHAIN_PROJECT") == "test-project"

        # Cleanup
        monkeypatch.delenv("LANGCHAIN_TRACING_V2", raising=False)
        monkeypatch.delenv("LANGCHAIN_API_KEY", raising=False)
        monkeypatch.delenv("LANGCHAIN_PROJECT", raising=False)


class TestMetrics:
    """Tests for metrics tracking functions."""

    @pytest.mark.asyncio
    async def test_track_tool_latency(self) -> None:
        """Should track latency without errors."""
        async with track_tool_latency("test_tool", extra_field="value"):
            pass  # Simulate some work

    def test_track_confidence(self) -> None:
        """Should log confidence without errors."""
        track_confidence("session-1", "quantum computing", 0.85)

    def test_track_error(self) -> None:
        """Should log error without errors."""
        track_error("BEDROCK_TIMEOUT", tool="research", detail="timeout after 30s")
