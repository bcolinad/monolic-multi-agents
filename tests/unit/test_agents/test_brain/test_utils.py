"""Unit tests for agent utility functions."""

from __future__ import annotations

from src.agents.brain.utils import strip_markdown_fences


class TestStripMarkdownFences:
    """Tests for strip_markdown_fences."""

    def test_json_fence(self) -> None:
        """Should strip ```json ... ``` fences."""
        text = '```json\n{"key": "value"}\n```'
        assert strip_markdown_fences(text) == '{"key": "value"}'

    def test_plain_fence(self) -> None:
        """Should strip ``` ... ``` fences without language tag."""
        text = '```\n{"key": "value"}\n```'
        assert strip_markdown_fences(text) == '{"key": "value"}'

    def test_no_fence(self) -> None:
        """Should return content unchanged when no fences present."""
        text = '{"key": "value"}'
        assert strip_markdown_fences(text) == '{"key": "value"}'

    def test_whitespace_around_fences(self) -> None:
        """Should handle leading/trailing whitespace around fences."""
        text = '  \n```json\n{"key": "value"}\n```\n  '
        assert strip_markdown_fences(text) == '{"key": "value"}'

    def test_multiline_content(self) -> None:
        """Should preserve multiline content inside fences."""
        text = '```json\n{\n    "key": "value",\n    "list": [1, 2, 3]\n}\n```'
        result = strip_markdown_fences(text)
        assert '"key": "value"' in result
        assert '"list": [1, 2, 3]' in result

    def test_empty_string(self) -> None:
        """Should handle empty string."""
        assert strip_markdown_fences("") == ""

    def test_non_json_fence_language(self) -> None:
        """Should strip fences with other language tags."""
        text = "```python\nprint('hello')\n```"
        assert strip_markdown_fences(text) == "print('hello')"
