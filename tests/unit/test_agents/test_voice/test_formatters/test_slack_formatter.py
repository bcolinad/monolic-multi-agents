"""Unit tests for Slack Block Kit formatter."""

from __future__ import annotations

from typing import Any

from src.agents.voice.formatters.slack_formatter import format_slack_blocks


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


class TestFormatSlackBlocks:
    """Tests for the format_slack_blocks function."""

    def test_full_analysis_returns_all_sections(self) -> None:
        blocks, _fallback = format_slack_blocks(_full_analysis())

        types = [b["type"] for b in blocks]
        assert "header" in types
        assert "section" in types
        assert "divider" in types
        assert "context" in types
        assert len(blocks) > 0

    def test_header_contains_topic(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        header = blocks[0]
        assert header["type"] == "header"
        assert "Quantum Computing" in header["text"]["text"]

    def test_summary_in_section(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        section = blocks[1]
        assert section["type"] == "section"
        assert "advancing rapidly" in section["text"]["text"]

    def test_key_findings_section(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        section_texts = [
            b["text"]["text"] for b in blocks if b["type"] == "section" and "Key Findings" in b["text"].get("text", "")
        ]
        assert len(section_texts) == 1
        assert "Finding one" in section_texts[0]
        assert "Finding two" in section_texts[0]

    def test_temporal_changes_section(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        section_texts = [
            b["text"]["text"]
            for b in blocks
            if b["type"] == "section" and "Temporal Changes" in b["text"].get("text", "")
        ]
        assert len(section_texts) == 1
        assert "Google" in section_texts[0]
        assert "72" in section_texts[0]
        assert "105" in section_texts[0]

    def test_sources_section(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        section_texts = [
            b["text"]["text"] for b in blocks if b["type"] == "section" and "Sources" in b["text"].get("text", "")
        ]
        assert len(section_texts) == 1
        assert "Source A" in section_texts[0]
        assert "90%" in section_texts[0]

    def test_source_without_url_uses_plain_title(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        section_texts = [
            b["text"]["text"] for b in blocks if b["type"] == "section" and "Sources" in b["text"].get("text", "")
        ]
        # Source B has no URL, should show plain title
        assert "Source B" in section_texts[0]

    def test_confidence_in_context(self) -> None:
        blocks, _ = format_slack_blocks(_full_analysis())
        context = [b for b in blocks if b["type"] == "context"]
        assert len(context) == 1
        elements_text = " ".join(e["text"] for e in context[0]["elements"])
        assert "85%" in elements_text

    def test_empty_sections_are_omitted(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "Test",
            "summary": "A summary",
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }
        blocks, _ = format_slack_blocks(analysis)

        section_texts = [
            b.get("text", {}).get("text", "") for b in blocks if b["type"] == "section"
        ]
        assert not any("Key Findings" in t for t in section_texts)
        assert not any("Sources" in t for t in section_texts)
        assert not any("Temporal Changes" in t for t in section_texts)

    def test_fallback_text(self) -> None:
        _, fallback = format_slack_blocks(_full_analysis())
        assert "*Research: Quantum Computing*" in fallback
        assert "advancing rapidly" in fallback
        assert "Finding one" in fallback

    def test_minimal_input(self) -> None:
        blocks, fallback = format_slack_blocks({})
        assert len(blocks) >= 1
        assert blocks[0]["type"] == "header"
        assert "Research Analysis" in blocks[0]["text"]["text"]
        assert isinstance(fallback, str)

    def test_truncation_of_long_text(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "Test",
            "summary": "x" * 5000,
            "key_findings": [],
            "confidence": 0.5,
            "sources": [],
            "temporal_changes": [],
        }
        blocks, _ = format_slack_blocks(analysis)
        summary_section = blocks[1]
        assert len(summary_section["text"]["text"]) <= 3000

    def test_confidence_formatting_percentage(self) -> None:
        analysis: dict[str, Any] = {
            "topic": "Test",
            "summary": "",
            "confidence": 0.42,
        }
        blocks, _ = format_slack_blocks(analysis)
        context = [b for b in blocks if b["type"] == "context"]
        elements_text = " ".join(e["text"] for e in context[0]["elements"])
        assert "42%" in elements_text
