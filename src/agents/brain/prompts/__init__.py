"""Agent prompt templates.

Centralized prompt definitions for all LLM-calling nodes.
Each module exposes:
  - A system prompt constant  (e.g. RESEARCH_SYSTEM_PROMPT)
  - A user prompt template     (e.g. RESEARCH_USER_TEMPLATE)
  - A composed ChatPromptTemplate (e.g. RESEARCH_PROMPT)
"""

from src.agents.brain.prompts.analyze import (
    ANALYSIS_PROMPT,
    ANALYSIS_SYSTEM_PROMPT,
    ANALYSIS_USER_TEMPLATE,
)
from src.agents.brain.prompts.map_reduce import MAP_PROMPT
from src.agents.brain.prompts.research import (
    RESEARCH_PROMPT,
    RESEARCH_SYSTEM_PROMPT,
    RESEARCH_USER_TEMPLATE,
)

__all__ = [
    "ANALYSIS_PROMPT",
    "ANALYSIS_SYSTEM_PROMPT",
    "ANALYSIS_USER_TEMPLATE",
    "MAP_PROMPT",
    "RESEARCH_PROMPT",
    "RESEARCH_SYSTEM_PROMPT",
    "RESEARCH_USER_TEMPLATE",
]
