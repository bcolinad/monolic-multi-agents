"""Prompts for the map phase of map-reduce analysis.

MAP_PROMPT summarizes a single document chunk with respect to the research topic.
"""

from langchain_core.prompts import ChatPromptTemplate

MAP_SYSTEM_PROMPT = """\
You are a research assistant. Summarize the following document chunk \
with respect to the given research topic. Extract key facts, entities, \
and any temporal data mentioned.

Output format:
You MUST respond with valid JSON in this exact structure:
{{
    "chunk_summary": "concise summary of the chunk",
    "key_facts": ["fact 1", "fact 2"],
    "entities_mentioned": ["entity1", "entity2"],
    "temporal_data": ["any dates, time ranges, or temporal references"]
}}

Constraints:
- Respond ONLY with valid JSON — no markdown fences, no extra text
- Focus on information relevant to the research topic
- Be concise but preserve important details"""

MAP_USER_TEMPLATE = """\
Research Topic: {topic}

Document Chunk:
{chunk}"""

MAP_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", MAP_SYSTEM_PROMPT),
        ("human", MAP_USER_TEMPLATE),
    ]
)
