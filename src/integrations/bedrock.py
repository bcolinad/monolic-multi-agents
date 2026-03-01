"""AWS Bedrock integration — BedrockEmbeddings.

Uses LangChain modern packages (langchain_aws). For LLM instances use
``src.integrations.llm.get_llm_for_provider("bedrock", model_id)`` instead.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import structlog
from langchain_aws import BedrockEmbeddings

from src.config import get_settings

logger = structlog.get_logger(__name__)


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

    if settings.bedrock_endpoint_url:
        kwargs["endpoint_url"] = settings.bedrock_endpoint_url

    logger.info(
        "bedrock_embeddings_initialized",
        model_id=settings.bedrock_embedding_model_id,
        region=settings.aws_region,
    )

    return BedrockEmbeddings(**kwargs)
