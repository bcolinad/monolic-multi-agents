"""Prompt template for classifying user intent and extracting delivery details."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

CLASSIFY_INTENT_SYSTEM = (
    "You are a routing classifier for a research and delivery system. "
    "Analyze the user query and determine the intent.\n\n"
    "Classify the intent as ONE of:\n"
    '- "research_only": The user wants research/analysis but no delivery '
    "(e.g., 'What is quantum computing?', 'Analyze AI trends').\n"
    '- "delivery_only": The user wants to deliver/send a previous result '
    "without new research (e.g., 'Send the last report to user@example.com').\n"
    '- "research_and_delivery": The user wants research AND delivery '
    "(e.g., 'Research AI trends and send to #general', "
    "'Analyze quantum computing and email results to alice@corp.com').\n"
    '- "clarification_needed": The user mentions sending/delivering but '
    "provides no email address or Slack channel, AND the request is ambiguous "
    "(e.g., 'Send the report' with no recipient).\n\n"
    "Extract delivery details from the query:\n"
    "- Email addresses (e.g., user@example.com)\n"
    "- Slack channels (e.g., #general, #research-updates)\n"
    "- Which delivery channels the user explicitly wants "
    '("slack", "email", or both)\n\n'
    "Output ONLY valid JSON with NO extra text:\n"
    '{{"intent": "...", "email": "...", "slack_channel": "...", '
    '"delivery_channels": [...], "clarification": "..."}}\n\n'
    "Rules:\n"
    '- "email" should be the extracted email address, or "" if none found.\n'
    '- "slack_channel" should be the extracted channel name '
    '(with or without #), or "" if none found.\n'
    '- "delivery_channels" is a list of channels the user WANTS. '
    'Possible values: "slack", "email". Examples:\n'
    '  - User says "send to #general" → ["slack"]\n'
    '  - User says "email to alice@corp.com" → ["email"]\n'
    '  - User says "send to #general and email to alice@corp.com" → ["slack", "email"]\n'
    '  - User says "send by Slack, not email" → ["slack"]\n'
    '  - User says "only by email, do not send to Slack" → ["email"]\n'
    "  - If no delivery is mentioned → []\n"
    "  - IMPORTANT: If the user explicitly excludes a channel "
    '(e.g., "not by email", "don\'t send Slack"), do NOT include it.\n'
    '- "clarification" should explain what is missing when '
    'intent is "clarification_needed", or "" otherwise.\n'
    "- IMPORTANT: If the query contains research verbs "
    "(research, analyze, investigate, study, look into, find out, etc.) "
    "AND mentions delivery, ALWAYS classify as "
    '"research_and_delivery", never "delivery_only".\n'
    '- "delivery_only" is ONLY for queries that reference a previous/existing '
    "result and want to send it (e.g., 'Send the last report', "
    "'Forward the previous analysis').\n"
    "- If the query is purely about research with no delivery mention, "
    'classify as "research_only".'
)

CLASSIFY_INTENT_USER = "User query: {query}"

CLASSIFY_INTENT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", CLASSIFY_INTENT_SYSTEM),
        ("human", CLASSIFY_INTENT_USER),
    ]
)
