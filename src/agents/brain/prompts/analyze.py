"""Prompts for the analyze node.

System prompt defines the analysis-synthesis role.
User prompt template accepts the topic and retrieved context.
ANALYSIS_PROMPT composes both into a ready-to-use ChatPromptTemplate.
"""

from langchain_core.prompts import ChatPromptTemplate

from src.agents.brain.prompts._components import (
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
    "reasoning": "Brief explanation of your confidence level",
    "information_gaps": ["gap 1 if needs_more_info is true, otherwise empty list"]
}}

If external context is provided, ground your analysis in it. Each document in the
context is labeled with a header like ``[Document N — title (relevance: 0.95)]``.
You MUST populate the "sources" array with one entry per document you referenced.
Use the title from the header as "title", quote the most relevant sentence as
"snippet", and use the relevance score from the header as "relevance_score".
If no external context is available, use your own knowledge to answer the research
topic — clearly note that the analysis is based on general knowledge, set confidence
lower (0.4-0.6), and leave the sources list empty.
Only set needs_more_info to true if the topic itself is too vague to analyze.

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
