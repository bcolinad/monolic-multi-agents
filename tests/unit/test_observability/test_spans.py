"""Tests for @traced_node and @traced_tool decorators."""

from __future__ import annotations

from typing import Any

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from src.observability.spans import traced_node, traced_tool

# Set up a single TracerProvider for the entire module to avoid
# "Overriding of current TracerProvider is not allowed" errors.
_exporter = InMemorySpanExporter()
_provider = TracerProvider()
_provider.add_span_processor(SimpleSpanProcessor(_exporter))
trace.set_tracer_provider(_provider)


@pytest.fixture(autouse=True)
def _clear_spans() -> None:
    """Clear exported spans between tests."""
    _exporter.clear()


class TestTracedNode:
    """Tests for the @traced_node decorator."""

    async def test_traced_node_creates_span(self) -> None:
        @traced_node("test_node")
        async def my_node(state: dict[str, Any]) -> dict[str, Any]:
            return {"result": "ok"}

        state = {"session_id": "sess-123"}
        result = await my_node(state)

        assert result == {"result": "ok"}
        spans = _exporter.get_finished_spans()
        assert len(spans) == 1
        span = spans[0]
        assert span.name == "agent.node.test_node"
        assert span.attributes is not None
        assert span.attributes["agent.node.name"] == "test_node"
        assert span.attributes["agent.session_id"] == "sess-123"

    async def test_traced_node_records_error(self) -> None:
        @traced_node("failing_node")
        async def my_node(state: dict[str, Any]) -> dict[str, Any]:
            msg = "node failed"
            raise ValueError(msg)

        with pytest.raises(ValueError, match="node failed"):
            await my_node({"session_id": "sess-err"})

        spans = _exporter.get_finished_spans()
        assert len(spans) == 1
        span = spans[0]
        assert span.status.status_code == StatusCode.ERROR
        assert span.events  # exception recorded


class TestTracedTool:
    """Tests for the @traced_tool decorator."""

    async def test_traced_tool_creates_span_and_metrics(self) -> None:
        @traced_tool("test_tool")
        async def my_tool(query: str) -> list[str]:
            return [query]

        result = await my_tool("hello")

        assert result == ["hello"]
        spans = _exporter.get_finished_spans()
        assert len(spans) == 1
        span = spans[0]
        assert span.name == "agent.tool.test_tool"
        assert span.attributes is not None
        assert span.attributes["agent.tool.name"] == "test_tool"

    async def test_traced_tool_records_error_on_failure(self) -> None:
        @traced_tool("failing_tool")
        async def my_tool() -> None:
            msg = "tool failed"
            raise RuntimeError(msg)

        with pytest.raises(RuntimeError, match="tool failed"):
            await my_tool()

        spans = _exporter.get_finished_spans()
        assert len(spans) == 1
        span = spans[0]
        assert span.status.status_code == StatusCode.ERROR
        assert span.events  # exception recorded
