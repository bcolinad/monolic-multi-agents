"""Cloud-based prompt management with Redis cache and local fallback.

Fallback chain: Redis cache (1h TTL) → Cloud API (Bedrock/Vertex AI) → local templates.
"""

from __future__ import annotations

from typing import Any

import structlog

from src.config import get_settings

logger = structlog.get_logger(__name__)

_REDIS_PROMPT_PREFIX = "prompt_cache:"
_REDIS_PROMPT_TTL = 3600  # 1 hour


def _redis_cache_key(prompt_name: str, provider: str) -> str:
    """Build the Redis cache key for a prompt."""
    return f"{_REDIS_PROMPT_PREFIX}{provider}:{prompt_name}"


async def _get_cached_prompt(prompt_name: str, provider: str) -> str | None:
    """Try to fetch a prompt from Redis cache."""
    try:
        from src.integrations.redis import get_redis_client

        client = get_redis_client()
        key = _redis_cache_key(prompt_name, provider)
        cached: str | None = await client.get(key)
        if cached:
            logger.debug("prompt_cache_hit", prompt_name=prompt_name, provider=provider)
        return cached
    except Exception as exc:
        logger.warning("prompt_cache_read_failed", error=str(exc))
        return None


async def _set_cached_prompt(prompt_name: str, provider: str, content: str) -> None:
    """Cache a prompt in Redis with TTL."""
    try:
        from src.integrations.redis import get_redis_client

        client = get_redis_client()
        key = _redis_cache_key(prompt_name, provider)
        await client.set(key, content, ex=_REDIS_PROMPT_TTL)
        logger.debug("prompt_cached", prompt_name=prompt_name, provider=provider)
    except Exception as exc:
        logger.warning("prompt_cache_write_failed", error=str(exc))


def _resolve_bedrock_prompt_id(client: Any, prompt_name: str) -> str | None:
    """Resolve a prompt name to its Bedrock prompt ID.

    Checks configured ID mapping first, then falls back to listing prompts.

    Args:
        client: The bedrock-agent boto3 client.
        prompt_name: The logical prompt name.

    Returns:
        The Bedrock prompt ID or None if not found.
    """
    settings = get_settings()

    # Fast path: use pre-configured ID mapping from BEDROCK_PROMPT_IDS
    configured_ids = settings.bedrock_prompt_ids
    if prompt_name in configured_ids:
        return configured_ids[prompt_name]

    # Slow path: list prompts and find by name
    try:
        paginator = client.get_paginator("list_prompts")
        for page in paginator.paginate():
            for summary in page.get("promptSummaries", []):
                if summary.get("name") == prompt_name:
                    prompt_id: str | None = summary.get("id")
                    return prompt_id
    except Exception as exc:
        logger.debug("bedrock_prompt_list_failed", prompt_name=prompt_name, error=str(exc))

    return None


def _get_bedrock_prompt(prompt_name: str) -> str | None:
    """Fetch a prompt from AWS Bedrock Prompt Management.

    Resolves the prompt name to its Bedrock ID (via config or listing),
    then fetches the prompt content by ID.

    Args:
        prompt_name: The logical prompt name (e.g. ``"research_system"``).

    Returns:
        The prompt content string or None if not found.
    """
    settings = get_settings()
    if not settings.bedrock_prompt_management_enabled:
        return None

    try:
        import boto3

        kwargs: dict[str, Any] = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            kwargs["endpoint_url"] = settings.aws_endpoint_url

        client = boto3.client("bedrock-agent", **kwargs)

        prompt_id = _resolve_bedrock_prompt_id(client, prompt_name)
        if not prompt_id:
            logger.debug("bedrock_prompt_id_not_found", prompt_name=prompt_name)
            return None

        response = client.get_prompt(promptIdentifier=prompt_id)
        variants = response.get("variants", [])
        if variants:
            template_config = variants[0].get("templateConfiguration", {})
            text_config = template_config.get("text", {})
            text: str | None = text_config.get("text")
            return text
    except Exception as exc:
        logger.debug("bedrock_prompt_fetch_failed", prompt_name=prompt_name, error=str(exc))

    return None


def _resolve_vertexai_prompt_id(client: Any, prompt_name: str) -> str | None:
    """Resolve a prompt name to its Vertex AI prompt ID.

    Checks configured ID mapping first, then falls back to listing prompts
    and matching by ``dataset.display_name``.

    Args:
        client: The ``vertexai.Client`` instance.
        prompt_name: The logical prompt name.

    Returns:
        The Vertex AI prompt ID or None if not found.
    """
    settings = get_settings()

    # Fast path: use pre-configured ID mapping from VERTEXAI_PROMPT_IDS
    configured_ids = settings.vertexai_prompt_ids
    if prompt_name in configured_ids:
        return configured_ids[prompt_name]

    # Slow path: list prompts and find by display_name
    try:
        for ref in client.prompts.list():
            prompt_id: str = getattr(ref, "prompt_id", "") or ""
            if not prompt_id:
                continue
            try:
                prompt_obj = client.prompts.get(prompt_id=prompt_id)
                dataset = getattr(prompt_obj, "dataset", None)
                found_name: str = ""
                if dataset:
                    found_name = getattr(dataset, "display_name", "") or ""
                if found_name == prompt_name:
                    return prompt_id
            except Exception as inner_exc:
                logger.debug("vertexai_prompt_get_failed", prompt_id=prompt_id, error=str(inner_exc))
    except Exception as exc:
        logger.debug("vertexai_prompt_list_failed", prompt_name=prompt_name, error=str(exc))

    return None


def _get_vertexai_prompt(prompt_name: str) -> str | None:
    """Fetch a prompt from Vertex AI Prompt Management.

    Uses ``vertexai.Client`` API to resolve prompt name → ID, then fetches
    the prompt content. Extracts text from ``prompt_data.contents``.

    Args:
        prompt_name: The logical prompt name (e.g. ``"research_system"``).

    Returns:
        The prompt content string or None if not found.
    """
    settings = get_settings()
    if not settings.vertexai_prompt_management_enabled:
        return None

    try:
        import vertexai

        client = vertexai.Client(
            project=settings.google_project or None,
            location=settings.google_location or None,
        )

        prompt_id = _resolve_vertexai_prompt_id(client, prompt_name)
        if not prompt_id:
            logger.debug("vertexai_prompt_id_not_found", prompt_name=prompt_name)
            return None

        prompt_obj = client.prompts.get(prompt_id=prompt_id)
        prompt_data = getattr(prompt_obj, "prompt_data", None)
        if prompt_data is None:
            return None

        # Extract text from PromptData.contents (list of Content objects)
        contents = getattr(prompt_data, "contents", None)
        if contents:
            texts: list[str] = []
            for content_item in contents:
                parts = getattr(content_item, "parts", [])
                for part in parts:
                    text = getattr(part, "text", None)
                    if text:
                        texts.append(text)
            if texts:
                return " ".join(texts)

        # Try system_instruction fallback
        sys_instr = getattr(prompt_data, "system_instruction", None)
        if sys_instr:
            parts = getattr(sys_instr, "parts", [])
            texts = [getattr(p, "text", "") for p in parts if getattr(p, "text", None)]
            if texts:
                return " ".join(texts)

        return None
    except Exception as exc:
        logger.debug("vertexai_prompt_fetch_failed", prompt_name=prompt_name, error=str(exc))

    return None


_CLOUD_FETCHERS: dict[str, Any] = {
    "bedrock": _get_bedrock_prompt,
    "vertexai": _get_vertexai_prompt,
}


async def get_prompt(prompt_name: str, provider: str, fallback_content: str) -> str:
    """Fetch a prompt with cloud-first, Redis cache, and local fallback.

    Fallback chain:
    1. Redis cache (TTL 1h)
    2. Cloud API (Bedrock Agent / Vertex AI)
    3. Local fallback content

    Args:
        prompt_name: The prompt identifier.
        provider: The LLM provider (``"bedrock"`` or ``"vertexai"``).
        fallback_content: Local template content to use if cloud fetch fails.

    Returns:
        The prompt content string.
    """
    # 1. Try Redis cache
    cached = await _get_cached_prompt(prompt_name, provider)
    if cached:
        return cached

    # 2. Try cloud API
    fetcher = _CLOUD_FETCHERS.get(provider)
    if fetcher:
        cloud_content: str | None = fetcher(prompt_name)
        if cloud_content:
            await _set_cached_prompt(prompt_name, provider, cloud_content)
            logger.info("prompt_loaded_from_cloud", prompt_name=prompt_name, provider=provider)
            return cloud_content

    # 3. Local fallback
    logger.debug("prompt_using_local_fallback", prompt_name=prompt_name, provider=provider)
    return fallback_content
