"""Prompt template for formatting analysis results into delivery messages.

.. deprecated::
    Formatting is now deterministic via ``src.agents.voice.formatters``.
    This module is retained for backward compatibility but is no longer
    used by the Voice agent pipeline.
"""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

FORMAT_MESSAGE_SYSTEM = (
    "You are a professional research communications assistant. "
    "Your job is to format research analysis results for delivery.\n\n"
    "Given an analysis result, produce THREE outputs as valid JSON:\n"
    "1. A concise Slack message using Slack markdown formatting\n"
    "2. An HTML email body with the full analysis details\n"
    "3. An email subject line derived from the summary\n\n"
    "Output JSON format:\n"
    '{{"slack_message": "...", "email_body": "...", "email_subject": "..."}}'
)

FORMAT_MESSAGE_USER = (
    "Original Query: {query}\n"
    "Format the following analysis result for delivery:\n\n"
    "Topic: {topic}\n"
    "Summary: {summary}\n"
    "Key Findings: {key_findings}\n"
    "Confidence: {confidence}\n"
    "Sources: {sources}\n"
    "Temporal Changes: {temporal_changes}"
)

FORMAT_MESSAGE_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", FORMAT_MESSAGE_SYSTEM),
        ("human", FORMAT_MESSAGE_USER),
    ]
)
