"""Prompt caching utilities for Anthropic models on AWS Bedrock.

Adds ``cache_control`` metadata to system messages so Bedrock can cache
repeated prompt prefixes. Vertex AI context caching requires 32K+ tokens,
which is typically not met by current prompts — so it's a no-op there.
"""

from __future__ import annotations

from typing import Any

import structlog
from langchain_core.messages import SystemMessage

logger = structlog.get_logger(__name__)


def wrap_system_message_for_cache(message: SystemMessage, provider: str) -> SystemMessage:
    """Add cache_control metadata to a system message for prompt caching.

    For Bedrock (Anthropic models), adds ``{"type": "ephemeral"}`` cache
    control.  For other providers, returns the message unchanged.

    Args:
        message: The system message to wrap.
        provider: The LLM provider name (``"bedrock"`` or ``"vertexai"``).

    Returns:
        The message with cache metadata (or unchanged for non-Bedrock).
    """
    if provider != "bedrock":
        return message

    content = message.content
    if isinstance(content, str):
        # Convert string content to a list with cache control block
        cached_content: list[str | dict[str, Any]] = [
            {
                "type": "text",
                "text": content,
                "cache_control": {"type": "ephemeral"},
            }
        ]
        return SystemMessage(content=cached_content)

    if isinstance(content, list):
        # Add cache_control to the last block
        new_content = list(content)
        if new_content:
            last_block = dict(new_content[-1]) if isinstance(new_content[-1], dict) else new_content[-1]
            if isinstance(last_block, dict):
                last_block["cache_control"] = {"type": "ephemeral"}
                new_content[-1] = last_block
        return SystemMessage(content=new_content)

    return message
