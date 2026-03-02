"""Unit tests for the LangGraph agent graph."""

from __future__ import annotations

from src.agents.brain.graph import _check_intake_error, _should_continue_research


class TestGraphRouting:
    """Tests for graph conditional routing functions."""

    def test_check_intake_error_with_error(self) -> None:
        """Should route to error_handler when intake has error."""
        state = {"error": "Empty query", "topic": ""}
        assert _check_intake_error(state) == "error_handler"

    def test_check_intake_error_without_error(self) -> None:
        """Should route to research when intake succeeds."""
        state = {"error": None, "topic": "test"}
        assert _check_intake_error(state) == "research"

    def test_should_continue_with_error(self) -> None:
        """Should route to error_handler when error is present."""
        state = {"error": "something failed", "needs_more_info": False, "iteration": 1, "max_iterations": 3}
        assert _should_continue_research(state) == "error_handler"

    def test_should_continue_needs_more_info(self) -> None:
        """Should loop back to research when more info needed and under limit."""
        state = {"error": None, "needs_more_info": True, "iteration": 1, "max_iterations": 3}
        assert _should_continue_research(state) == "research"

    def test_should_continue_at_max_iterations(self) -> None:
        """Should proceed to format_output when at max iterations."""
        state = {"error": None, "needs_more_info": True, "iteration": 3, "max_iterations": 3}
        assert _should_continue_research(state) == "format_output"

    def test_should_continue_no_more_info_needed(self) -> None:
        """Should proceed to format_output when analysis is complete."""
        state = {"error": None, "needs_more_info": False, "iteration": 1, "max_iterations": 3}
        assert _should_continue_research(state) == "format_output"


class TestBuildGraph:
    """Tests for graph compilation."""

    def test_graph_compiles(self) -> None:
        """Graph should compile without errors."""
        from src.agents.brain.graph import build_brain_graph

        graph = build_brain_graph()
        assert graph is not None
