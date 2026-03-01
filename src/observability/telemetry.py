"""OpenTelemetry infrastructure observability setup.

Configures TracerProvider, MeterProvider, and auto-instrumentation for
Redis, botocore, and httpx. Complementary to LangSmith (LLM tracing).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from src.config import Settings

logger = structlog.get_logger(__name__)

_otel_initialized = False


def configure_otel(settings: Settings) -> None:
    """Set up OpenTelemetry tracing and metrics providers.

    Configures:
    - TracerProvider with TraceIdRatioBased sampler + OTLP gRPC exporter
    - MeterProvider with PeriodicExportingMetricReader + OTLP gRPC exporter
    - Auto-instrumentation for Redis, botocore, httpx

    Args:
        settings: Application settings with OTel configuration.
    """
    global _otel_initialized

    if not settings.otel_enabled:
        logger.info("otel_disabled")
        return

    if _otel_initialized:
        logger.debug("otel_already_initialized")
        return

    from opentelemetry import metrics, trace
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

    resource = Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": "1.0.0",
            "deployment.environment": settings.app_env,
        }
    )

    # Tracing
    if settings.otel_traces_enabled:
        sampler = TraceIdRatioBased(settings.otel_trace_sample_rate)
        tracer_provider = TracerProvider(resource=resource, sampler=sampler)
        span_exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_endpoint, insecure=True)
        tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
        trace.set_tracer_provider(tracer_provider)
        logger.info(
            "otel_tracing_configured",
            endpoint=settings.otel_exporter_endpoint,
            sample_rate=settings.otel_trace_sample_rate,
        )

    # Metrics
    if settings.otel_metrics_enabled:
        metric_exporter = OTLPMetricExporter(endpoint=settings.otel_exporter_endpoint, insecure=True)
        metric_reader = PeriodicExportingMetricReader(
            metric_exporter,
            export_interval_millis=settings.otel_metric_export_interval_ms,
        )
        meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
        metrics.set_meter_provider(meter_provider)
        logger.info("otel_metrics_configured", endpoint=settings.otel_exporter_endpoint)

    # Auto-instrumentation
    from opentelemetry.instrumentation.botocore import BotocoreInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.instrumentation.redis import RedisInstrumentor

    RedisInstrumentor().instrument()
    BotocoreInstrumentor().instrument()  # type: ignore[no-untyped-call]
    HTTPXClientInstrumentor().instrument()

    _otel_initialized = True
    logger.info("otel_configured", service=settings.otel_service_name)


def instrument_fastapi_app(app: object, *, enabled: bool = True) -> None:
    """Apply FastAPI auto-instrumentation.

    Args:
        app: The FastAPI application instance.
        enabled: Whether OTel is enabled.
    """
    if not enabled:
        return

    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app, excluded_urls="health")  # type: ignore[arg-type]
    logger.info("otel_fastapi_instrumented")


def shutdown_otel() -> None:
    """Flush and shut down OTel providers gracefully."""
    global _otel_initialized

    if not _otel_initialized:
        return

    from opentelemetry import metrics, trace

    tracer_provider = trace.get_tracer_provider()
    if hasattr(tracer_provider, "shutdown"):
        tracer_provider.shutdown()

    meter_provider = metrics.get_meter_provider()
    if hasattr(meter_provider, "shutdown"):
        meter_provider.shutdown()

    _otel_initialized = False
    logger.info("otel_shutdown_complete")


def reset_otel_state() -> None:
    """Reset the initialization flag. For testing only."""
    global _otel_initialized
    _otel_initialized = False
