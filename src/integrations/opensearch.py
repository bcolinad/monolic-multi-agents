"""OpenSearch integration — vector store for semantic search.

Uses LangChain OpenSearchVectorSearch with BedrockEmbeddings.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import structlog
from langchain_community.vectorstores import OpenSearchVectorSearch

from src.config import get_settings
from src.integrations.bedrock import get_embeddings

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def get_vector_store() -> OpenSearchVectorSearch:
    """Return a cached OpenSearchVectorSearch instance.

    Configures the vector store with BedrockEmbeddings for semantic search.

    Returns:
        OpenSearchVectorSearch connected to the configured OpenSearch cluster.
    """
    settings = get_settings()

    kwargs: dict[str, Any] = {
        "opensearch_url": settings.opensearch_endpoint,
        "index_name": settings.opensearch_index,
        "embedding_function": get_embeddings(),
        "http_auth": (settings.opensearch_username, settings.opensearch_password),
        "use_ssl": not settings.is_local,
        "verify_certs": not settings.is_local,
    }

    logger.info(
        "opensearch_vector_store_initialized",
        endpoint=settings.opensearch_endpoint,
        index=settings.opensearch_index,
    )

    return OpenSearchVectorSearch(**kwargs)
