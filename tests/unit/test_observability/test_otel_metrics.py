"""Smoke tests for OTel metric instruments."""

from __future__ import annotations

from src.observability.otel_metrics import (
    agent_active_runs,
    agent_error_count,
    agent_node_duration,
    agent_run_count,
    agent_tool_duration,
    agent_tool_error_count,
    agent_tool_invocation_count,
    db_operation_duration,
    http_error_count,
    http_request_count,
    http_request_duration,
)


class TestMetricInstruments:
    """Smoke tests: all instruments can be called without error."""

    def test_histograms_record(self) -> None:
        http_request_duration.record(0.123, {"method": "POST", "endpoint": "/test", "status_code": "200"})
        agent_node_duration.record(0.5, {"node.name": "intake"})
        agent_tool_duration.record(0.3, {"tool.name": "search"})
        db_operation_duration.record(0.05, {"db.system": "redis"})

    def test_counters_add(self) -> None:
        http_request_count.add(1, {"method": "POST", "endpoint": "/test"})
        agent_run_count.add(1, {"endpoint": "/api/v1/agents/brain"})
        agent_tool_invocation_count.add(1, {"tool.name": "search"})
        http_error_count.add(1, {"status_code": "500", "endpoint": "/test"})
        agent_error_count.add(1, {"error.code": "TEST_ERROR"})
        agent_tool_error_count.add(1, {"tool.name": "search", "error.type": "ValueError"})

    def test_up_down_counter(self) -> None:
        agent_active_runs.add(1)
        agent_active_runs.add(1)
        agent_active_runs.add(-1)
        agent_active_runs.add(-1)
