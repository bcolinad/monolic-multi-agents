"""Span decorator helpers for agent nodes and tools.

Provides @traced_node and @traced_tool decorators that create OTel spans,
record durations on metric instruments, and capture errors.
"""

from __future__ import annotations

import functools
import time
from collections.abc import Callable
from typing import Any

from opentelemetry import trace

from src.observability.otel_metrics import (
    agent_node_duration,
    agent_tool_duration,
    agent_tool_error_count,
    agent_tool_invocation_count,
)

_tracer = trace.get_tracer("research-analyst-agent", "1.0.0")


def traced_node(name: str) -> Callable[..., Any]:
    """Decorator that wraps an async node function with OTel tracing.

    Creates a span ``agent.node.{name}``, sets attributes, records
    duration on the ``agent_node_duration`` histogram, and records
    exceptions on the span.

    Args:
        name: Node name used in span and metric attributes.
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(state: dict[str, Any], *args: Any, **kwargs: Any) -> Any:
            session_id = state.get("session_id", "")
            with _tracer.start_as_current_span(f"agent.node.{name}") as span:
                span.set_attribute("agent.node.name", name)
                span.set_attribute("agent.session_id", session_id)
                start = time.monotonic()
                try:
                    result = await func(state, *args, **kwargs)
                    return result
                except Exception as exc:
                    span.set_status(trace.StatusCode.ERROR, str(exc))
                    span.record_exception(exc)
                    raise
                finally:
                    duration = time.monotonic() - start
                    agent_node_duration.record(duration, {"node.name": name})

        return wrapper

    return decorator


def traced_tool(name: str) -> Callable[..., Any]:
    """Decorator that wraps an async tool inner function with OTel tracing.

    Creates a span ``agent.tool.{name}``, records invocation count,
    duration, and error count on the corresponding metric instruments.

    Args:
        name: Tool name used in span and metric attributes.
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            with _tracer.start_as_current_span(f"agent.tool.{name}") as span:
                span.set_attribute("agent.tool.name", name)
                agent_tool_invocation_count.add(1, {"tool.name": name})
                start = time.monotonic()
                try:
                    result = await func(*args, **kwargs)
                    return result
                except Exception as exc:
                    span.set_status(trace.StatusCode.ERROR, str(exc))
                    span.record_exception(exc)
                    agent_tool_error_count.add(1, {"tool.name": name, "error.type": type(exc).__name__})
                    raise
                finally:
                    duration = time.monotonic() - start
                    agent_tool_duration.record(duration, {"tool.name": name})

        return wrapper

    return decorator
