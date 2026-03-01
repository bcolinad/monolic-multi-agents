"""Prompts for the analyze node.

System prompt defines the analysis-synthesis role.
User prompt template accepts the topic and retrieved context.
ANALYSIS_PROMPT composes both into a ready-to-use ChatPromptTemplate.
"""

from langchain_core.prompts import ChatPromptTemplate

from src.agent.prompts._components import (
    ANALYST_ROLE,
    SHARED_CONSTRAINTS,
    SHARED_GUIDELINES,
)

# ---------------------------------------------------------------------------
# System prompt  — [Role] + [Expertise] + [Guidelines] + [Output Format] + [Constraints]
#
# Uses string concatenation (not f-strings) so that only ChatPromptTemplate
# escaping applies: {{ and }} produce literal braces in the final prompt.
# ---------------------------------------------------------------------------

ANALYSIS_SYSTEM_PROMPT = (
    ANALYST_ROLE
    + """

Your expertise includes:
- Synthesizing information from multiple heterogeneous sources
- Identifying temporal patterns and tracking fact evolution
- Assessing confidence levels based on source quality and consistency
- Producing concise, actionable executive summaries

"""
    + SHARED_GUIDELINES
    + """

Output format:
You MUST respond with valid JSON in this exact structure:
{{
    "summary": "Executive summary of your analysis",
    "key_findings": ["finding 1", "finding 2"],
    "temporal_changes": [
        {{
            "entity": "entity name",
            "attribute": "what changed",
            "old_value": "previous value or null",
            "new_value": "current value",
            "valid_from": "ISO date",
            "source": "source of this fact"
        }}
    ],
    "confidence": 0.85,
    "sources": [
        {{"title": "source title", "snippet": "relevant excerpt", "relevance_score": 0.9}}
    ],
    "needs_more_info": false,
    "reasoning": "Brief explanation of your confidence level"
}}

If you don't have enough information, set needs_more_info to true and explain what's missing.

"""
    + SHARED_CONSTRAINTS
)

# ---------------------------------------------------------------------------
# User prompt template
# ---------------------------------------------------------------------------

ANALYSIS_USER_TEMPLATE = """\
Research Topic: {topic}

Retrieved Context:
{context}

Please produce your structured analysis."""

# ---------------------------------------------------------------------------
# Composed prompt  — ready to use in the analyze node
# ---------------------------------------------------------------------------

ANALYSIS_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", ANALYSIS_SYSTEM_PROMPT),
        ("human", ANALYSIS_USER_TEMPLATE),
    ]
)
