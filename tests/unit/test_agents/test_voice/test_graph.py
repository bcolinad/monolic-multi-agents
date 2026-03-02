"""Unit tests for Voice agent graph."""

from __future__ import annotations


class TestBuildVoiceGraph:
    """Tests for voice graph compilation."""

    def test_voice_graph_compiles(self) -> None:
        from src.agents.voice.graph import build_voice_graph

        graph = build_voice_graph()
        assert graph is not None
