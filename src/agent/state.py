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
        llm_client_type: LLM provider ("bedrock" or "vertexai").
        llm_client_model_id: Optional model ID override for the LLM provider.
        llm_client_model_fallback_id: Optional fallback model ID when primary is unavailable.
        retrieved_context: Documents retrieved from knowledge base.
        temporal_facts: Facts retrieved from temporal store.
        user_context: User preferences and history.
        research_plan: Parsed research plan from LLM (search_queries, entities_to_track, etc.).
        analysis: Raw analysis from LLM.
        analysis_feedback: Feedback from analyze node when needs_more_info is True.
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
    llm_client_type: str
    llm_client_model_id: str
    llm_client_model_fallback_id: str | None
    retrieved_context: list[dict[str, Any]]
    temporal_facts: list[dict[str, Any]]
    user_context: dict[str, Any]
    research_plan: dict[str, Any]
    analysis: str
    analysis_feedback: str
    result: dict[str, Any]
    error: str | None
    needs_more_info: bool
    iteration: int
    max_iterations: int
