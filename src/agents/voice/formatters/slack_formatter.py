"""Deterministic Slack Block Kit formatter for analysis results.

Replaces the LLM-based FORMAT_MESSAGE_PROMPT with a pure function that
produces consistent, rich Block Kit messages every time.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

_MAX_TEXT_LENGTH = 3000
_MAX_BLOCKS = 50


def _truncate(text: str, limit: int = _MAX_TEXT_LENGTH) -> str:
    """Truncate text to fit Slack's block text limit."""
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def format_slack_blocks(analysis: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """Build Slack Block Kit blocks from an analysis result dict.

    Args:
        analysis: AnalysisResult dict with topic, summary, key_findings,
                  confidence, sources, temporal_changes, generated_at.

    Returns:
        Tuple of (blocks list, fallback plain-text string).
    """
    topic = analysis.get("topic", "Research Analysis")
    summary = analysis.get("summary", "")
    key_findings: list[str] = analysis.get("key_findings", [])
    confidence: float = analysis.get("confidence", 0.0)
    sources: list[dict[str, Any]] = analysis.get("sources", [])
    temporal_changes: list[dict[str, Any]] = analysis.get("temporal_changes", [])
    generated_at: str = analysis.get("generated_at", "")

    blocks: list[dict[str, Any]] = []

    # 1. Header
    blocks.append({
        "type": "header",
        "text": {"type": "plain_text", "text": _truncate(f"Research: {topic}", 150)},
    })

    # 2. Executive summary
    if summary:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": _truncate(summary)},
        })

    # 3. Key Findings (conditional)
    if key_findings:
        bullets = "\n".join(f"\u2022 {finding}" for finding in key_findings)
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": _truncate(f"*Key Findings*\n{bullets}"),
            },
        })

    # 4. Temporal Changes (conditional)
    if temporal_changes:
        lines: list[str] = []
        for change in temporal_changes:
            entity = change.get("entity", "")
            attribute = change.get("attribute", "")
            old = change.get("old_value", change.get("previous", ""))
            new = change.get("new_value", change.get("current", ""))
            lines.append(f"\u2022 *{entity}* \u2014 {attribute}: {old} \u2192 {new}")
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": _truncate("*Temporal Changes*\n" + "\n".join(lines)),
            },
        })

    # 5. Sources (conditional)
    if sources:
        source_lines: list[str] = []
        for src in sources:
            title = src.get("title", "Untitled")
            url = src.get("url", "")
            relevance = src.get("relevance", 0.0)
            pct = int(relevance * 100) if isinstance(relevance, float) and relevance <= 1.0 else int(relevance)
            link = f"<{url}|{title}>" if url else title
            source_lines.append(f"\u2022 {link} ({pct}%)")
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": _truncate("*Sources*\n" + "\n".join(source_lines)),
            },
        })

    # 6. Context block — confidence + timestamp
    confidence_pct = int(confidence * 100) if isinstance(confidence, float) and confidence <= 1.0 else int(confidence)
    ts = generated_at or datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
    context_elements: list[dict[str, Any]] = [
        {"type": "mrkdwn", "text": f"Confidence: *{confidence_pct}%*"},
        {"type": "mrkdwn", "text": f"Generated: {ts}"},
    ]
    blocks.append({"type": "context", "elements": context_elements})

    # Enforce block limit
    blocks = blocks[:_MAX_BLOCKS]

    # Build fallback plain text
    fallback_parts = [f"*Research: {topic}*"]
    if summary:
        fallback_parts.append(summary)
    for finding in key_findings:
        fallback_parts.append(f"\u2022 {finding}")
    fallback = "\n".join(fallback_parts)

    return blocks, fallback
