"""LangGraph agent state definition.

The AgentState flows through all graph nodes. Each node reads from and
writes to specific keys. LangGraph manages state persistence via
DynamoDB checkpointer.
"""

from __future__ import annotations

from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class AgentState(TypedDict):
    """State schema for the Research Agent graph.

    Attributes:
        messages: Conversation messages (LangGraph manages append via add_messages).
        query: The original user research query.
        topic: Extracted research topic.
        user_id: User identifier for personalization.
        session_id: Session identifier for checkpointing.
        retrieved_context: Documents retrieved from knowledge base.
        temporal_facts: Facts retrieved from temporal store.
        user_context: User preferences and history.
        analysis: Raw analysis from LLM.
        result: Final typed AnalysisResult dict.
        error: Error information if a node fails.
        needs_more_info: Whether the agent needs to loop back for more research.
        iteration: Current research iteration count.
        max_iterations: Maximum research iterations allowed.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    query: str
    topic: str
    user_id: str
    session_id: str
    retrieved_context: list[dict[str, Any]]
    temporal_facts: list[dict[str, Any]]
    user_context: dict[str, Any]
    analysis: str
    result: dict[str, Any]
    error: str | None
    needs_more_info: bool
    iteration: int
    max_iterations: int
