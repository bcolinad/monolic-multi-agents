"""Supervisor agent state definition.

The SupervisorState orchestrates sub-agent invocations and collects
their results and audit logs.
"""

from __future__ import annotations

from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class SupervisorState(TypedDict):
    """State schema for the Supervisor Agent graph.

    Attributes:
        messages: Conversation messages (LangGraph manages append via add_messages).
        query: The original user research query.
        user_id: User identifier.
        session_id: Session identifier.
        llm_client_type: LLM provider ("bedrock" or "vertexai").
        llm_client_model_id: Model ID for the LLM provider.
        llm_client_model_fallback_id: Optional fallback model ID.
        max_iterations: Maximum research iterations.
        intent: Classified intent from LLM routing
            ("research_only", "delivery_only", "research_and_delivery",
            "clarification_needed").
        extracted_email: Email address extracted from user query (or empty).
        extracted_slack_channel: Slack channel extracted from user query (or empty).
        delivery_channels: Explicit delivery channels requested by user
            (e.g. ["slack"], ["email"], ["slack", "email"]).
        clarification_needed: Message explaining what info is missing (or empty).
        brain_result: AnalysisResult dict from Brain agent.
        voice_result: Delivery status dict from Voice agent.
        agent_logs: List of AgentLogEntry dicts for audit trail.
        routed_agents: Ordered list of agents that were invoked.
        routing_decision: Human-readable explanation of why the supervisor
            routed the query to each agent.
        current_agent: Current routing state ("brain", "voice", or "done").
        error: Error information if a node fails.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    query: str
    user_id: str
    session_id: str
    llm_client_type: str
    llm_client_model_id: str
    llm_client_model_fallback_id: str | None
    max_iterations: int
    intent: str
    extracted_email: str
    extracted_slack_channel: str
    delivery_channels: list[str]
    clarification_needed: str
    brain_result: dict[str, Any]
    voice_result: dict[str, Any]
    agent_logs: list[dict[str, Any]]
    routed_agents: list[str]
    routing_decision: str
    current_agent: str
    error: str | None
