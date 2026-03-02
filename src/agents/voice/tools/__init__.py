"""Voice agent tools — Slack and Email MCP integrations."""

from src.agents.voice.tools.email_search_inbox import email_search_inbox
from src.agents.voice.tools.email_send import email_send
from src.agents.voice.tools.slack_search_messages import slack_search_messages
from src.agents.voice.tools.slack_send_message import slack_send_message

__all__ = [
    "email_search_inbox",
    "email_send",
    "slack_search_messages",
    "slack_send_message",
]
