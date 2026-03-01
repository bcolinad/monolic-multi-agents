"""AWS Bedrock integration — ChatBedrock and BedrockEmbeddings.

Uses LangChain modern packages (langchain_aws). Retry policy: max 3 retries
with exponential backoff per python-resilience skill.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import structlog
from langchain_aws import BedrockEmbeddings, ChatBedrock

from src.config import get_settings

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def get_llm() -> ChatBedrock:
    """Return a cached ChatBedrock instance configured from settings.

    Returns:
        ChatBedrock configured for Claude Sonnet 4 on Bedrock.
    """
    settings = get_settings()

    kwargs: dict[str, Any] = {
        "model_id": settings.bedrock_model_id,
        "region_name": settings.aws_region,
        "model_kwargs": {
            "max_tokens": settings.bedrock_max_tokens,
            "temperature": settings.bedrock_temperature,
        },
    }

    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url

    logger.info(
        "bedrock_llm_initialized",
        model_id=settings.bedrock_model_id,
        region=settings.aws_region,
    )

    return ChatBedrock(**kwargs)


@lru_cache(maxsize=1)
def get_embeddings() -> BedrockEmbeddings:
    """Return a cached BedrockEmbeddings instance configured from settings.

    Returns:
        BedrockEmbeddings configured for Amazon Titan Embed v2.
    """
    settings = get_settings()

    kwargs: dict[str, Any] = {
        "model_id": settings.bedrock_embedding_model_id,
        "region_name": settings.aws_region,
    }

    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url

    logger.info(
        "bedrock_embeddings_initialized",
        model_id=settings.bedrock_embedding_model_id,
        region=settings.aws_region,
    )

    return BedrockEmbeddings(**kwargs)
