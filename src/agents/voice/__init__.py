"""The Voice Agent — formats and delivers analysis results.

Handles delivery via Slack MCP and Email MCP integrations.
"""

__all__ = ["build_voice_graph"]

from src.agents.voice.graph import build_voice_graph
