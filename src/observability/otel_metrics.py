"""OpenTelemetry metric instruments — Four Golden Signals.

Latency, Traffic, Errors, Saturation. All attributes are bounded
cardinality (no user_id, session_id, or query text).
"""

from __future__ import annotations

from opentelemetry import metrics

_meter = metrics.get_meter("research-analyst-agent", "1.0.0")

# ── Latency (Histograms) ──────────────────────────────
http_request_duration = _meter.create_histogram(
    name="http.server.request.duration",
    description="HTTP request duration in seconds",
    unit="s",
)

agent_node_duration = _meter.create_histogram(
    name="agent.node.duration",
    description="Agent graph node execution duration in seconds",
    unit="s",
)

agent_tool_duration = _meter.create_histogram(
    name="agent.tool.duration",
    description="Agent tool invocation duration in seconds",
    unit="s",
)

db_operation_duration = _meter.create_histogram(
    name="db.operation.duration",
    description="Database operation duration in seconds",
    unit="s",
)

# ── Traffic (Counters) ────────────────────────────────
http_request_count = _meter.create_counter(
    name="http.server.request.count",
    description="Total HTTP requests",
)

agent_run_count = _meter.create_counter(
    name="agent.run.count",
    description="Total agent runs",
)

agent_tool_invocation_count = _meter.create_counter(
    name="agent.tool.invocation.count",
    description="Total agent tool invocations",
)

# ── Errors (Counters) ─────────────────────────────────
http_error_count = _meter.create_counter(
    name="http.server.error.count",
    description="Total HTTP server errors",
)

agent_error_count = _meter.create_counter(
    name="agent.error.count",
    description="Total agent errors",
)

agent_tool_error_count = _meter.create_counter(
    name="agent.tool.error.count",
    description="Total agent tool errors",
)

# ── Saturation (UpDownCounters) ───────────────────────
agent_active_runs = _meter.create_up_down_counter(
    name="agent.active_runs",
    description="Currently active agent runs",
)

# ── Self-Improvement ─────────────────────────────────
self_improvement_evaluation_count = _meter.create_counter(
    name="self_improvement.evaluation.count",
    description="Total self-improvement evaluations run",
)

self_improvement_evaluation_duration = _meter.create_histogram(
    name="self_improvement.evaluation.duration",
    description="Self-improvement evaluation duration in seconds",
    unit="s",
)

self_improvement_analysis_report_count = _meter.create_counter(
    name="self_improvement.analysis.report.count",
    description="Total analysis reports generated",
)

self_improvement_proposal_count = _meter.create_counter(
    name="self_improvement.proposal.count",
    description="Total prompt proposals generated",
)

self_improvement_safety_check_count = _meter.create_counter(
    name="self_improvement.proposal.safety_check.count",
    description="Total safety checks run on proposals",
)
