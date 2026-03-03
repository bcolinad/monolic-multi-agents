"""AWS Bedrock Guardrails integration.

Provides configuration for Bedrock guardrails including content filters,
PII detection, and denied topic policies. The guardrail must be pre-created
in the AWS console or via ``create_research_guardrail()``.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.config import get_settings

logger = structlog.get_logger(__name__)


def get_guardrail_config() -> dict[str, Any] | None:
    """Return guardrail kwargs for ChatBedrock if configured.

    Returns:
        Dict with ``guardrailIdentifier``, ``guardrailVersion``, and
        ``trace`` keys, or None if no guardrail is configured.
    """
    settings = get_settings()
    if not settings.bedrock_guardrail_id:
        return None
    return {
        "guardrailIdentifier": settings.bedrock_guardrail_id,
        "guardrailVersion": settings.bedrock_guardrail_version,
        "trace": "enabled",
    }


def create_research_guardrail(name: str = "monolic-multi-agents-guardrail") -> dict[str, Any]:
    """Create or update a Bedrock guardrail with the full research safety suite.

    Creates a guardrail with:
    - Content filters (hate, violence, sexual, misconduct, prompt attack) at HIGH
    - PII detection (email/phone/name anonymized, SSN/CC blocked)
    - Denied topics (illegal activities, weapons manufacturing)

    Args:
        name: The guardrail name.

    Returns:
        The create_guardrail API response.
    """
    import boto3

    settings = get_settings()

    kwargs: dict[str, Any] = {"region_name": settings.aws_region}
    if settings.bedrock_endpoint_url:
        kwargs["endpoint_url"] = settings.bedrock_endpoint_url

    client = boto3.client("bedrock", **kwargs)

    guardrail_params: dict[str, Any] = {
        "name": name,
        "description": "Safety guardrail for the Monolic Multi-Agents system",
        "blockedInputMessaging": "Your request was blocked by our safety filters. Please rephrase your query.",
        "blockedOutputsMessaging": "The response was blocked by our safety filters.",
        "contentPolicyConfig": {
            "filtersConfig": [
                {"type": "SEXUAL", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                {"type": "VIOLENCE", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                {"type": "HATE", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                {"type": "INSULTS", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                {"type": "MISCONDUCT", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                {"type": "PROMPT_ATTACK", "inputStrength": "HIGH", "outputStrength": "NONE"},
            ]
        },
        "sensitiveInformationPolicyConfig": {
            "piiEntitiesConfig": [
                {"type": "EMAIL", "action": "ANONYMIZE"},
                {"type": "PHONE", "action": "ANONYMIZE"},
                {"type": "NAME", "action": "ANONYMIZE"},
                {"type": "US_SOCIAL_SECURITY_NUMBER", "action": "BLOCK"},
                {"type": "CREDIT_DEBIT_CARD_NUMBER", "action": "BLOCK"},
            ]
        },
        "topicPolicyConfig": {
            "topicsConfig": [
                {
                    "name": "illegal-activities",
                    "definition": "Requests for information about conducting illegal activities",
                    "type": "DENY",
                },
                {
                    "name": "weapons-manufacturing",
                    "definition": "Requests for instructions on manufacturing weapons or explosives",
                    "type": "DENY",
                },
            ]
        },
    }

    response: dict[str, Any] = client.create_guardrail(**guardrail_params)
    logger.info(
        "guardrail_created",
        guardrail_id=response.get("guardrailId"),
        version=response.get("version"),
    )
    return response
