"""Generate prompt improvement proposals using LLM analysis."""

from __future__ import annotations

import json
import time
from typing import Any

import structlog
from langchain_core.prompts import ChatPromptTemplate
from ulid import ULID

from src.config import get_settings
from src.integrations.llm import invoke_llm_with_fallback
from src.observability.otel_metrics import self_improvement_proposal_count
from src.self_improvement.analysis.repository import get_analysis_report
from src.self_improvement.prompts.repository import put_proposal

logger = structlog.get_logger(__name__)

PROMPT_IMPROVEMENT_SYSTEM = """\
You are a prompt engineering expert analyzing the performance \
of the Monolic Multi-Agents system. Analyze quality metrics and error patterns, then propose \
specific improvements to the agent's prompts.

You will receive:
1. The current prompt text
2. Quality analysis report (scores, trends, error patterns)
3. Example evaluation records showing failures

Output ONLY valid JSON:
{{
    "proposed_prompt": "Full text of the improved prompt",
    "change_description": "What changed and why",
    "expected_improvement": "Expected impact on which metrics"
}}

Constraints:
- Preserve existing JSON output format requirements
- Preserve SECURITY constraints about treating user input as data
- Do not remove existing behavioral guidelines unless replacing with better ones
- Make targeted, minimal changes — not a full rewrite
- Focus on the weakest metrics identified in the analysis"""

PROMPT_IMPROVEMENT_USER = """\
Current prompt ({prompt_name}):
---
{current_prompt}
---

Analysis Report:
- Avg Relevancy: {avg_relevancy}
- Avg Faithfulness: {avg_faithfulness}
- Avg Hallucination: {avg_hallucination}
- Pass Rate: {pass_rate}
- Error Patterns: {error_patterns}
- Quality Trends: {quality_trends}
- Improvement Areas: {improvement_areas}"""

_PROMPT_IMPROVEMENT_TEMPLATE = ChatPromptTemplate.from_messages(
    [
        ("system", PROMPT_IMPROVEMENT_SYSTEM),
        ("human", PROMPT_IMPROVEMENT_USER),
    ]
)

# Registry mapping prompt names to their source locations
_PROMPT_REGISTRY: dict[str, tuple[str, str]] = {
    "research_system": ("src.agents.brain.prompts.research", "RESEARCH_SYSTEM_PROMPT"),
    "research_user": ("src.agents.brain.prompts.research", "RESEARCH_USER_TEMPLATE"),
    "analysis_system": ("src.agents.brain.prompts.analyze", "ANALYSIS_SYSTEM_PROMPT"),
    "analysis_user": ("src.agents.brain.prompts.analyze", "ANALYSIS_USER_TEMPLATE"),
    "map_system": ("src.agents.brain.prompts.map_reduce", "MAP_SYSTEM_PROMPT"),
    "map_user": ("src.agents.brain.prompts.map_reduce", "MAP_USER_TEMPLATE"),
}


def _get_current_prompt(prompt_name: str) -> str:
    """Resolve a prompt name to its current text content."""
    if prompt_name not in _PROMPT_REGISTRY:
        raise ValueError(f"Unknown prompt name: {prompt_name}. Valid: {list(_PROMPT_REGISTRY.keys())}")

    module_path, attr_name = _PROMPT_REGISTRY[prompt_name]
    import importlib

    module = importlib.import_module(module_path)
    prompt_text: str = getattr(module, attr_name)
    return prompt_text


def _parse_llm_response(content: str) -> dict[str, str]:
    """Extract JSON from LLM response, handling markdown fences."""
    text = content.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:])
        if text.endswith("```"):
            text = text[:-3]
    try:
        result: dict[str, str] = json.loads(text)
        return result
    except json.JSONDecodeError:
        return {
            "proposed_prompt": text,
            "change_description": "LLM response was not valid JSON — raw text preserved",
            "expected_improvement": "Unknown",
        }


async def generate_proposal(
    *,
    report_id: str,
    prompt_name: str,
    created_by: str = "",
) -> dict[str, Any]:
    """Generate a prompt improvement proposal from an analysis report.

    Uses the LLM to analyze the report and propose targeted prompt changes.

    Returns:
        The prompt proposal dict.
    """
    settings = get_settings()
    report = get_analysis_report(report_id)
    if not report:
        raise ValueError(f"Analysis report not found: {report_id}")

    current_prompt = _get_current_prompt(prompt_name)

    model_id = settings.prompt_improvement_model_id or "us.anthropic.claude-sonnet-4-20250514-v1:0"

    invoke_kwargs = {
        "prompt_name": prompt_name,
        "current_prompt": current_prompt,
        "avg_relevancy": report.get("avg_relevancy", "0.0"),
        "avg_faithfulness": report.get("avg_faithfulness", "0.0"),
        "avg_hallucination": report.get("avg_hallucination", "0.0"),
        "pass_rate": report.get("pass_rate", "0.0"),
        "error_patterns": json.dumps(report.get("error_patterns", []), indent=2),
        "quality_trends": json.dumps(report.get("quality_trends", []), indent=2),
        "improvement_areas": json.dumps(report.get("improvement_areas", []), indent=2),
    }

    response = await invoke_llm_with_fallback(
        prompt=_PROMPT_IMPROVEMENT_TEMPLATE,
        invoke_kwargs=invoke_kwargs,
        client_type="bedrock",
        model_id=model_id,
    )

    content = response.content if isinstance(response.content, str) else str(response.content)
    parsed = _parse_llm_response(content)

    usage = getattr(response, "usage_metadata", None) or {}
    generation_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else getattr(usage, "output_tokens", 0)

    proposal_id = str(ULID())
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    proposal: dict[str, Any] = {
        "proposal_id": proposal_id,
        "prompt_name": prompt_name,
        "report_id": report_id,
        "current_prompt": current_prompt,
        "proposed_prompt": parsed.get("proposed_prompt", ""),
        "change_description": parsed.get("change_description", ""),
        "expected_improvement": parsed.get("expected_improvement", ""),
        "safety_status": "pending",
        "bedrock_guardrail_result": None,
        "vertexai_safety_result": None,
        "review_status": "pending",
        "reviewed_by": None,
        "reviewed_at": None,
        "review_notes": None,
        "created_at": created_at,
        "model_id": model_id,
        "generation_tokens": generation_tokens,
    }

    put_proposal(proposal)

    self_improvement_proposal_count.add(1, {"prompt_name": prompt_name})

    logger.info(
        "proposal_generated",
        proposal_id=proposal_id,
        prompt_name=prompt_name,
        report_id=report_id,
    )

    return proposal
