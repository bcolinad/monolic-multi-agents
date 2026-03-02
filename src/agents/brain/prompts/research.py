"""Prompts for the research node.

System prompt defines the research-planning role.
User prompt template accepts the topic from agent state.
RESEARCH_PROMPT composes both into a ready-to-use ChatPromptTemplate.
"""

from langchain_core.prompts import ChatPromptTemplate

from src.agents.brain.prompts._components import (
    ANALYST_ROLE,
    SHARED_CONSTRAINTS,
)

# ---------------------------------------------------------------------------
# System prompt  — [Role] + [Expertise] + [Guidelines] + [Output Format] + [Constraints]
#
# Uses string concatenation (not f-strings) so that only ChatPromptTemplate
# escaping applies: {{ and }} produce literal braces in the final prompt.
# ---------------------------------------------------------------------------

RESEARCH_SYSTEM_PROMPT = (
    ANALYST_ROLE
    + """

Your expertise includes:
- Decomposing broad research questions into targeted search queries
- Identifying key entities and their attributes to track over time
- Determining relevant time ranges for temporal fact retrieval
- Prioritizing focus areas to maximize information quality

Guidelines:
- Break the topic into distinct, non-overlapping search queries
- Prefer specific entity names over vague terms
- Consider both current state and historical evolution of the topic
- When the topic is broad, narrow focus to the most impactful sub-areas

Output format:
Respond with a JSON object containing your research plan:
{{
    "search_queries": ["query1", "query2"],
    "entities_to_track": ["entity1", "entity2"],
    "time_range": {{"start": "description", "end": "description"}},
    "focus_areas": ["area1", "area2"]
}}

"""
    + SHARED_CONSTRAINTS
)

# ---------------------------------------------------------------------------
# User prompt template
# ---------------------------------------------------------------------------

RESEARCH_USER_TEMPLATE = """\
Research this topic: {topic}
{feedback_section}"""

# ---------------------------------------------------------------------------
# Composed prompt  — ready to use in the research node
# ---------------------------------------------------------------------------

RESEARCH_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", RESEARCH_SYSTEM_PROMPT),
        ("human", RESEARCH_USER_TEMPLATE),
    ]
)
