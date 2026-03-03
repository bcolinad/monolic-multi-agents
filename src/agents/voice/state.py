"""Voice agent state definition.

The VoiceState flows through all Voice graph nodes. It receives
an analysis result from the Brain agent and handles formatting
and delivery via Slack and Email MCP.
"""

from __future__ import annotations

from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class VoiceState(TypedDict):
    """State schema for the Voice Agent graph.

    Attributes:
        messages: Conversation messages (LangGraph manages append via add_messages).
        session_id: Session identifier.
        user_id: User identifier.
        query: Original user research query.
        llm_client_type: LLM provider ("bedrock" or "vertexai").
        llm_client_model_id: Model ID for the LLM provider.
        llm_client_model_fallback_id: Optional fallback model ID.
        user_email: User's email for email delivery.
        slack_channel: Target Slack channel.
        send_slack: Whether Slack delivery is requested (default True).
        send_email: Whether Email delivery is requested (default True).
        analysis_result: Input from Brain agent (AnalysisResult dict).
        slack_message: Formatted Slack message (plain-text fallback).
        slack_blocks: Slack Block Kit blocks for rich formatting.
        email_body: Formatted HTML email body.
        email_subject: Email subject line.
        slack_delivered: Whether Slack delivery succeeded.
        email_delivered: Whether Email delivery succeeded.
        slack_delivery_detail: Detail about Slack delivery.
        email_delivery_detail: Detail about Email delivery.
        error: Error information if a node fails.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    session_id: str
    user_id: str
    query: str
    llm_client_type: str
    llm_client_model_id: str
    llm_client_model_fallback_id: str | None
    user_email: str
    slack_channel: str
    send_slack: bool
    send_email: bool
    analysis_result: dict[str, Any]
    slack_message: str
    slack_blocks: list[dict[str, Any]]
    email_body: str
    email_subject: str
    slack_delivered: bool
    email_delivered: bool
    slack_delivery_detail: str
    email_delivery_detail: str
    error: str | None
