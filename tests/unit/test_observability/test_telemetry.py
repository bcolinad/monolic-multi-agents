"""Tests for OpenTelemetry configuration and lifecycle."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.config import Settings
from src.observability.telemetry import reset_otel_state


@pytest.fixture(autouse=True)
def _reset_otel() -> None:
    """Reset OTel state before and after each test."""
    reset_otel_state()
    yield  # type: ignore[misc]
    reset_otel_state()


def _make_settings(**overrides: object) -> Settings:
    return Settings(
        app_env="local",
        app_debug=True,
        app_log_level="DEBUG",
        aws_region="us-east-1",
        langsmith_api_key="",
        langsmith_tracing=False,
        **overrides,  # type: ignore[arg-type]
    )


class TestConfigureOtel:
    """Tests for configure_otel()."""

    def test_otel_disabled_does_nothing(self) -> None:
        from src.observability.telemetry import configure_otel

        settings = _make_settings(otel_enabled=False)

        with patch("opentelemetry.trace.set_tracer_provider") as mock_set:
            configure_otel(settings)
            mock_set.assert_not_called()

    def test_otel_enabled_configures_tracer(self) -> None:
        from src.observability.telemetry import configure_otel

        settings = _make_settings(otel_enabled=True)

        with (
            patch("opentelemetry.trace.set_tracer_provider") as mock_set_tracer,
            patch("opentelemetry.metrics.set_meter_provider"),
            patch("opentelemetry.exporter.otlp.proto.grpc.trace_exporter.OTLPSpanExporter"),
            patch("opentelemetry.exporter.otlp.proto.grpc.metric_exporter.OTLPMetricExporter"),
            patch("opentelemetry.instrumentation.redis.RedisInstrumentor"),
            patch("opentelemetry.instrumentation.botocore.BotocoreInstrumentor"),
            patch("opentelemetry.instrumentation.httpx.HTTPXClientInstrumentor"),
        ):
            configure_otel(settings)
            mock_set_tracer.assert_called_once()

    def test_otel_double_init_skips(self) -> None:
        from src.observability.telemetry import configure_otel

        settings = _make_settings(otel_enabled=True)

        with (
            patch("opentelemetry.trace.set_tracer_provider") as mock_set_tracer,
            patch("opentelemetry.metrics.set_meter_provider"),
            patch("opentelemetry.exporter.otlp.proto.grpc.trace_exporter.OTLPSpanExporter"),
            patch("opentelemetry.exporter.otlp.proto.grpc.metric_exporter.OTLPMetricExporter"),
            patch("opentelemetry.instrumentation.redis.RedisInstrumentor"),
            patch("opentelemetry.instrumentation.botocore.BotocoreInstrumentor"),
            patch("opentelemetry.instrumentation.httpx.HTTPXClientInstrumentor"),
        ):
            configure_otel(settings)
            configure_otel(settings)
            assert mock_set_tracer.call_count == 1


class TestShutdownOtel:
    """Tests for shutdown_otel()."""

    def test_shutdown_flushes_providers(self) -> None:
        from src.observability.telemetry import shutdown_otel

        mock_tracer_provider = MagicMock()
        mock_meter_provider = MagicMock()

        import src.observability.telemetry as tel_module

        tel_module._otel_initialized = True

        with (
            patch("opentelemetry.trace.get_tracer_provider", return_value=mock_tracer_provider),
            patch("opentelemetry.metrics.get_meter_provider", return_value=mock_meter_provider),
        ):
            shutdown_otel()

        mock_tracer_provider.shutdown.assert_called_once()
        mock_meter_provider.shutdown.assert_called_once()

    def test_shutdown_noop_when_not_initialized(self) -> None:
        from src.observability.telemetry import shutdown_otel

        with patch("opentelemetry.trace.get_tracer_provider") as mock_get:
            shutdown_otel()
            mock_get.assert_not_called()


class TestInstrumentFastApiApp:
    """Tests for instrument_fastapi_app()."""

    def test_instrument_fastapi_app_when_disabled(self) -> None:
        from src.observability.telemetry import instrument_fastapi_app

        app = MagicMock()
        with patch("opentelemetry.instrumentation.fastapi.FastAPIInstrumentor") as mock_instr:
            instrument_fastapi_app(app, enabled=False)
            mock_instr.instrument_app.assert_not_called()

    def test_instrument_fastapi_app_when_enabled(self) -> None:
        from src.observability.telemetry import instrument_fastapi_app

        app = MagicMock()
        with patch("opentelemetry.instrumentation.fastapi.FastAPIInstrumentor") as mock_instr:
            instrument_fastapi_app(app, enabled=True)
            mock_instr.instrument_app.assert_called_once()
