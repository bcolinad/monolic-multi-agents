"""Research Agent — The Brain.

Single LangGraph agent that orchestrates research, retrieval, analysis,
and delivery via a StateGraph.
"""

__all__ = ["build_brain_graph"]

from src.agents.brain.graph import build_brain_graph
