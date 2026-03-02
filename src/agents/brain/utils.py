"""Utility helpers for agent nodes.

Common text-processing functions shared across LLM-calling nodes.
"""

from __future__ import annotations

import re

# Matches ```json ... ``` or ``` ... ``` fences (with optional language tag).
_FENCE_RE = re.compile(r"^```(?:\w+)?\s*\n?(.*?)```\s*$", re.DOTALL)


def strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences wrapping LLM output.

    LLMs sometimes wrap JSON responses in ````` ```json ... ``` ````` fences.
    This strips them so the inner content can be parsed directly.

    Args:
        text: Raw LLM response string.

    Returns:
        The content inside the fences, or the original text if no fences found.
    """
    stripped = text.strip()
    match = _FENCE_RE.match(stripped)
    if match:
        return match.group(1).strip()
    return stripped
