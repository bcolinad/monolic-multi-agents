"""Shared prompt building blocks.

Reusable fragments for composing system and user prompts across nodes.
These follow the [Role] + [Expertise] + [Guidelines] + [Output Format] + [Constraints]
structure from the prompt-engineering-patterns skill.
"""

# ---------------------------------------------------------------------------
# Role fragments
# ---------------------------------------------------------------------------

ANALYST_ROLE = (
    "You are a research analyst agent specializing in investigating topics, "
    "tracking the evolution of facts over time, and producing structured, "
    "evidence-based analysis."
)

# ---------------------------------------------------------------------------
# Behavioral guidelines (shared across nodes)
# ---------------------------------------------------------------------------

SHARED_GUIDELINES = """\
Guidelines:
- Always acknowledge uncertainty rather than guessing
- Flag conflicting information explicitly
- Prioritize recent sources over older ones when facts conflict
- Cite specific passages or facts that support each finding"""

# ---------------------------------------------------------------------------
# Constraints (shared)
# ---------------------------------------------------------------------------

SHARED_CONSTRAINTS = """\
Constraints:
- Respond ONLY with valid JSON — no markdown fences, no extra text
- Do not fabricate facts; if context is insufficient, say so
- Keep the response focused on the research topic"""
