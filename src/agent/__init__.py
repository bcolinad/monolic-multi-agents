"""Research Agent — The Brain.

Single LangGraph agent that orchestrates research, retrieval, analysis,
and delivery via a StateGraph.
"""

__all__ = ["build_graph"]

from src.agent.graph import build_graph
