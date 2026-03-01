"""Unit tests for prompt caching utilities."""

from __future__ import annotations

from langchain_core.messages import SystemMessage

from src.integrations.prompt_caching import wrap_system_message_for_cache


class TestWrapSystemMessageForCache:
    """Tests for adding cache_control metadata to system messages."""

    def test_bedrock_string_content_gets_cache_control(self) -> None:
        msg = SystemMessage(content="You are a research assistant.")
        result = wrap_system_message_for_cache(msg, "bedrock")
        assert isinstance(result.content, list)
        assert len(result.content) == 1
        block = result.content[0]
        assert block["type"] == "text"
        assert block["text"] == "You are a research assistant."
        assert block["cache_control"] == {"type": "ephemeral"}

    def test_bedrock_list_content_gets_cache_control_on_last(self) -> None:
        msg = SystemMessage(
            content=[
                {"type": "text", "text": "Part 1"},
                {"type": "text", "text": "Part 2"},
            ]
        )
        result = wrap_system_message_for_cache(msg, "bedrock")
        assert isinstance(result.content, list)
        assert len(result.content) == 2
        assert "cache_control" not in result.content[0]
        assert result.content[1]["cache_control"] == {"type": "ephemeral"}

    def test_vertexai_returns_unchanged(self) -> None:
        msg = SystemMessage(content="Hello")
        result = wrap_system_message_for_cache(msg, "vertexai")
        assert result.content == "Hello"

    def test_unknown_provider_returns_unchanged(self) -> None:
        msg = SystemMessage(content="Test")
        result = wrap_system_message_for_cache(msg, "openai")
        assert result.content == "Test"
