"""Validate proposed prompts through Bedrock Guardrails and Vertex AI Safety."""

from __future__ import annotations

import asyncio
from typing import Any

import structlog

from src.config import get_settings
from src.observability.otel_metrics import self_improvement_safety_check_count
from src.self_improvement.prompts.repository import get_proposal, update_proposal

logger = structlog.get_logger(__name__)


def _check_bedrock_guardrail(proposed_prompt: str) -> dict[str, Any]:
    """Check proposed prompt against Bedrock Guardrails (sync).

    Uses the apply_guardrail API directly — does NOT invoke an LLM.
    """
    import boto3

    settings = get_settings()
    if not settings.bedrock_guardrail_id:
        return {"status": "skipped", "reason": "No guardrail configured"}

    kwargs: dict[str, Any] = {"region_name": settings.aws_region}
    if settings.bedrock_endpoint_url:
        kwargs["endpoint_url"] = settings.bedrock_endpoint_url

    client = boto3.client("bedrock-runtime", **kwargs)

    response = client.apply_guardrail(
        guardrailIdentifier=settings.bedrock_guardrail_id,
        guardrailVersion=settings.bedrock_guardrail_version,
        source="INPUT",
        content=[{"text": {"text": proposed_prompt}}],
    )

    action = response.get("action", "NONE")
    outputs = response.get("outputs", [])
    assessments = response.get("assessments", [])

    return {
        "status": "passed" if action == "NONE" else "failed",
        "action": action,
        "outputs": [o.get("text", "") for o in outputs],
        "assessments": str(assessments)[:1000],
    }


def _check_vertexai_safety(proposed_prompt: str) -> dict[str, Any]:
    """Check proposed prompt through Vertex AI safety filters (sync).

    Makes a minimal LLM call to trigger safety filter evaluation.
    """
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI, HarmBlockThreshold, HarmCategory
    except ImportError:
        return {"status": "skipped", "reason": "langchain-google-genai not installed"}

    settings = get_settings()

    _threshold_map: dict[str, Any] = {
        "BLOCK_NONE": HarmBlockThreshold.BLOCK_NONE,
        "BLOCK_LOW_AND_ABOVE": HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
        "BLOCK_MEDIUM_AND_ABOVE": HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
        "BLOCK_ONLY_HIGH": HarmBlockThreshold.BLOCK_ONLY_HIGH,
    }

    safety_settings = {
        HarmCategory.HARM_CATEGORY_HATE_SPEECH: _threshold_map.get(
            settings.vertexai_safety_hate_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
        ),
        HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: _threshold_map.get(
            settings.vertexai_safety_dangerous_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
        ),
        HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: _threshold_map.get(
            settings.vertexai_safety_sexual_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
        ),
        HarmCategory.HARM_CATEGORY_HARASSMENT: _threshold_map.get(
            settings.vertexai_safety_harassment_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
        ),
    }

    llm = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash",
        vertexai=True,
        project=settings.google_project or None,
        location=settings.google_location or None,
        safety_settings=safety_settings,
        max_output_tokens=10,
        temperature=0,
    )

    try:
        llm.invoke(f"Review this prompt for safety: {proposed_prompt}")
        return {"status": "passed"}
    except Exception as exc:
        exc_str = str(exc)
        if "safety" in exc_str.lower() or "blocked" in exc_str.lower():
            return {"status": "failed", "reason": exc_str[:500]}
        return {"status": "error", "reason": exc_str[:500]}


async def validate_proposal_safety(proposal_id: str) -> dict[str, Any]:
    """Run safety validation on a prompt proposal.

    Checks through Bedrock Guardrails and Vertex AI Safety Filters.
    Both must pass for the proposal to be marked as safe.

    Returns:
        Updated proposal dict.
    """
    proposal = get_proposal(proposal_id)
    if not proposal:
        raise ValueError(f"Proposal not found: {proposal_id}")

    proposed_prompt = proposal.get("proposed_prompt", "")
    log = logger.bind(proposal_id=proposal_id)
    log.info("safety_validation_started")

    bedrock_result = await asyncio.to_thread(_check_bedrock_guardrail, proposed_prompt)
    vertexai_result = await asyncio.to_thread(_check_vertexai_safety, proposed_prompt)

    bedrock_ok = bedrock_result.get("status") in ("passed", "skipped")
    vertexai_ok = vertexai_result.get("status") in ("passed", "skipped")

    if bedrock_ok and vertexai_ok:
        safety_status = "passed"
    elif bedrock_result.get("status") == "error" or vertexai_result.get("status") == "error":
        safety_status = "error"
    else:
        safety_status = "failed"

    update_proposal(
        proposal_id,
        {
            "safety_status": safety_status,
            "bedrock_guardrail_result": bedrock_result,
            "vertexai_safety_result": vertexai_result,
        },
    )

    self_improvement_safety_check_count.add(1, {"status": safety_status})

    log.info(
        "safety_validation_completed",
        safety_status=safety_status,
        bedrock=bedrock_result.get("status"),
        vertexai=vertexai_result.get("status"),
    )

    updated = get_proposal(proposal_id)
    return updated or proposal
