"""Deterministic HTML email formatter for analysis results.

Replaces the LLM-based FORMAT_MESSAGE_PROMPT with a pure function that
produces consistent, professional HTML emails with inline CSS.
"""

from __future__ import annotations

import html
from datetime import UTC, datetime
from typing import Any


def _escape(text: str) -> str:
    """HTML-escape dynamic content to prevent XSS."""
    return html.escape(str(text), quote=True)


def _confidence_color(confidence_pct: int) -> tuple[str, str]:
    """Return (background_color, label) for a confidence percentage."""
    if confidence_pct >= 70:
        return "#27ae60", "High"
    if confidence_pct >= 40:
        return "#f39c12", "Medium"
    return "#e74c3c", "Low"


def format_email(analysis: dict[str, Any]) -> tuple[str, str]:
    """Build a professional HTML email body from an analysis result dict.

    Args:
        analysis: AnalysisResult dict with topic, summary, key_findings,
                  confidence, sources, temporal_changes, generated_at.

    Returns:
        Tuple of (html_body, subject_line).
    """
    topic = analysis.get("topic", "Research Analysis")
    summary = analysis.get("summary", "")
    key_findings: list[str] = analysis.get("key_findings", [])
    confidence: float = analysis.get("confidence", 0.0)
    sources: list[dict[str, Any]] = analysis.get("sources", [])
    temporal_changes: list[dict[str, Any]] = analysis.get("temporal_changes", [])
    generated_at: str = analysis.get("generated_at", "")

    confidence_pct = int(confidence * 100) if isinstance(confidence, float) and confidence <= 1.0 else int(confidence)
    badge_bg, badge_label = _confidence_color(confidence_pct)
    ts = _escape(generated_at or datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC"))

    # Start building HTML
    sections: list[str] = []

    # Header
    sections.append(
        '<div style="background-color:#1a1a2e;padding:24px 32px;border-radius:8px 8px 0 0;">'
        f'<h1 style="color:#ffffff;margin:0;font-size:22px;font-weight:600;">'
        f"{_escape(topic)}</h1>"
        "</div>"
    )

    # Summary section
    if summary:
        sections.append(
            '<div style="background-color:#f8f9fa;padding:20px 32px;border-left:4px solid #1a1a2e;">'
            f'<p style="margin:0;font-size:15px;line-height:1.6;color:#333333;">'
            f"{_escape(summary)}</p>"
            "</div>"
        )

    # Key Findings (conditional)
    if key_findings:
        items = "".join(
            f'<li style="margin-bottom:8px;color:#333333;">{_escape(f)}</li>'
            for f in key_findings
        )
        sections.append(
            '<div style="padding:20px 32px;">'
            '<h2 style="font-size:17px;color:#1a1a2e;margin:0 0 12px 0;">Key Findings</h2>'
            f'<ul style="margin:0;padding-left:20px;list-style-type:disc;">{items}</ul>'
            "</div>"
        )

    # Temporal Changes (conditional)
    if temporal_changes:
        rows = ""
        for change in temporal_changes:
            entity = _escape(change.get("entity", ""))
            attribute = _escape(change.get("attribute", ""))
            old = _escape(change.get("old_value", change.get("previous", "")))
            new = _escape(change.get("new_value", change.get("current", "")))
            rows += (
                "<tr>"
                f'<td style="padding:8px 12px;border-bottom:1px solid #eee;">{entity}</td>'
                f'<td style="padding:8px 12px;border-bottom:1px solid #eee;">{attribute}</td>'
                f'<td style="padding:8px 12px;border-bottom:1px solid #eee;">{old}</td>'
                f'<td style="padding:8px 12px;border-bottom:1px solid #eee;">{new}</td>'
                "</tr>"
            )
        sections.append(
            '<div style="padding:20px 32px;">'
            '<h2 style="font-size:17px;color:#1a1a2e;margin:0 0 12px 0;">Temporal Changes</h2>'
            '<table style="width:100%;border-collapse:collapse;font-size:14px;">'
            "<thead><tr>"
            '<th style="text-align:left;padding:8px 12px;border-bottom:2px solid #1a1a2e;color:#1a1a2e;">Entity</th>'
            '<th style="text-align:left;padding:8px 12px;border-bottom:2px solid #1a1a2e;color:#1a1a2e;">Attribute</th>'
            '<th style="text-align:left;padding:8px 12px;border-bottom:2px solid #1a1a2e;color:#1a1a2e;">Previous</th>'
            '<th style="text-align:left;padding:8px 12px;border-bottom:2px solid #1a1a2e;color:#1a1a2e;">Current</th>'
            "</tr></thead>"
            f"<tbody>{rows}</tbody>"
            "</table>"
            "</div>"
        )

    # Sources (conditional)
    if sources:
        rows = ""
        for src in sources:
            title = _escape(src.get("title", "Untitled"))
            url = src.get("url", "")
            relevance = src.get("relevance", 0.0)
            pct = int(relevance * 100) if isinstance(relevance, float) and relevance <= 1.0 else int(relevance)
            link = f'<a href="{_escape(url)}" style="color:#2980b9;text-decoration:none;">{title}</a>' if url else title
            bar_width = min(pct, 100)
            rows += (
                "<tr>"
                f'<td style="padding:8px 12px;border-bottom:1px solid #eee;">{link}</td>'
                f'<td style="padding:8px 12px;border-bottom:1px solid #eee;">'
                f'<div style="background-color:#ecf0f1;border-radius:4px;overflow:hidden;height:8px;width:100px;">'
                f'<div style="background-color:#2980b9;height:8px;width:{bar_width}px;"></div>'
                f"</div>"
                f'<span style="font-size:12px;color:#777;">{pct}%</span>'
                "</td>"
                "</tr>"
            )
        sections.append(
            '<div style="padding:20px 32px;">'
            '<h2 style="font-size:17px;color:#1a1a2e;margin:0 0 12px 0;">Sources</h2>'
            '<table style="width:100%;border-collapse:collapse;font-size:14px;">'
            "<thead><tr>"
            '<th style="text-align:left;padding:8px 12px;border-bottom:2px solid #1a1a2e;color:#1a1a2e;">Source</th>'
            '<th style="text-align:left;padding:8px 12px;border-bottom:2px solid #1a1a2e;color:#1a1a2e;">Relevance</th>'
            "</tr></thead>"
            f"<tbody>{rows}</tbody>"
            "</table>"
            "</div>"
        )

    # Confidence indicator
    sections.append(
        '<div style="padding:16px 32px;text-align:center;">'
        f'<span style="display:inline-block;padding:6px 16px;border-radius:16px;'
        f"background-color:{badge_bg};color:#ffffff;font-size:13px;font-weight:600;"
        f'">Confidence: {confidence_pct}% ({badge_label})</span>'
        "</div>"
    )

    # Footer
    sections.append(
        '<div style="padding:16px 32px;border-top:1px solid #eee;border-radius:0 0 8px 8px;">'
        f'<p style="margin:0;font-size:12px;color:#999999;text-align:center;">'
        f"Generated: {ts} | Research Analyst Agent</p>"
        "</div>"
    )

    body_content = "\n".join(sections)
    html_body = (
        "<!DOCTYPE html>"
        '<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1.0">'
        "</head><body>"
        '<div style="max-width:680px;margin:0 auto;font-family:Arial,Helvetica,sans-serif;'
        'border:1px solid #e0e0e0;border-radius:8px;overflow:hidden;">'
        f"{body_content}"
        "</div>"
        "</body></html>"
    )

    subject = f"Research Analysis: {topic}"

    return html_body, subject
