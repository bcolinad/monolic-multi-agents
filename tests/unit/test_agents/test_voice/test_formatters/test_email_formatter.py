"""Unit tests for HTML email formatter."""

from __future__ import annotations

from typing import Any

from src.agents.voice.formatters.email_formatter import format_email


def _full_analysis() -> dict[str, Any]:
    return {
        "topic": "Quantum Computing",
        "summary": "Quantum computing is advancing rapidly.",
        "key_findings": ["Finding one", "Finding two"],
        "confidence": 0.85,
        "sources": [
            {"title": "Source A", "url": "https://example.com/a", "relevance": 0.9},
            {"title": "Source B", "url": "", "relevance": 0.6},
        ],
        "temporal_changes": [
            {
                "entity": "Google",
                "attribute": "qubit_count",
                "old_value": "72",
                "new_value": "105",
            },
        ],
        "generated_at": "2026-01-15 10:00 UTC",
    }


class TestFormatEmail:
    """Tests for the format_email function."""

    def test_full_analysis_contains_all_sections(self) -> None:
        html_body, _subject = format_email(_full_analysis())

        assert "Quantum Computing" in html_body
        assert "advancing rapidly" in html_body
        assert "Finding one" in html_body
        assert "Finding two" in html_body
        assert "Google" in html_body
        assert "Source A" in html_body
        assert "85%" in html_body
        assert "2026-01-15" in html_body

    def test_subject_format(self) -> None:
        _, subject = format_email(_full_analysis())
        assert subject == "Research Analysis: Quantum Computing"

    def test_html_structure(self) -> None:
        html_body, _ = format_email(_full_analysis())
        assert html_body.startswith("<!DOCTYPE html>")
        assert "</html>" in html_body
        assert "<body>" in html_body

    def test_header_styling(self) -> None:
        html_body, _ = format_email(_full_analysis())
        assert "#1a1a2e" in html_body
        assert "Quantum Computing" in html_body

    def test_key_findings_conditional(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "Test",
            "summary": "Summary",
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }
        html_body, _ = format_email(analysis)
        assert "Key Findings" not in html_body

    def test_temporal_changes_conditional(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "Test",
            "summary": "Summary",
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }
        html_body, _ = format_email(analysis)
        assert "Temporal Changes" not in html_body

    def test_sources_conditional(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "Test",
            "summary": "Summary",
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }
        html_body, _ = format_email(analysis)
        assert ">Sources<" not in html_body

    def test_html_escaping(self) -> None:
        analysis: dict[str, Any] = {
            "topic": '<script>alert("xss")</script>',
            "summary": 'Text with <b>tags</b> & "quotes"',
            "key_findings": ['<img src="x" onerror="alert(1)">'],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }
        html_body, _subject = format_email(analysis)
        assert "<script>" not in html_body
        assert "&lt;script&gt;" in html_body
        assert "&amp;" in html_body
        assert '&quot;' in html_body or "&#x27;" in html_body
        assert '<img src="x"' not in html_body

    def test_confidence_high_green(self) -> None:
        analysis: dict[str, Any] = {"topic": "T", "confidence": 0.85}
        html_body, _ = format_email(analysis)
        assert "#27ae60" in html_body
        assert "High" in html_body

    def test_confidence_medium_amber(self) -> None:
        analysis: dict[str, Any] = {"topic": "T", "confidence": 0.55}
        html_body, _ = format_email(analysis)
        assert "#f39c12" in html_body
        assert "Medium" in html_body

    def test_confidence_low_red(self) -> None:
        analysis: dict[str, Any] = {"topic": "T", "confidence": 0.25}
        html_body, _ = format_email(analysis)
        assert "#e74c3c" in html_body
        assert "Low" in html_body

    def test_source_with_url_has_link(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "T",
            "confidence": 0.5,
            "sources": [{"title": "MySource", "url": "https://example.com", "relevance": 0.8}],
        }
        html_body, _ = format_email(analysis)
        assert 'href="https://example.com"' in html_body

    def test_source_without_url_plain_text(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "T",
            "confidence": 0.5,
            "sources": [{"title": "MySource", "url": "", "relevance": 0.8}],
        }
        html_body, _ = format_email(analysis)
        assert "MySource" in html_body
        assert "href" not in html_body.split("MySource")[0].split("Sources")[-1]

    def test_minimal_input(self) -> None:
        html_body, subject = format_email({})
        assert "Research Analysis" in html_body
        assert subject == "Research Analysis: Research Analysis"
        assert "<!DOCTYPE html>" in html_body

    def test_temporal_changes_table_structure(self) -> None:
        html_body, _ = format_email(_full_analysis())
        assert "Entity" in html_body
        assert "Attribute" in html_body
        assert "Previous" in html_body
        assert "Current" in html_body
        assert "72" in html_body
        assert "105" in html_body

    def test_footer_contains_generated_at(self) -> None:
        html_body, _ = format_email(_full_analysis())
        assert "2026-01-15 10:00 UTC" in html_body
        assert "Research Analyst Agent" in html_body
