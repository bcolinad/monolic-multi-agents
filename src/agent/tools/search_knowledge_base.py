"""Tool: search_knowledge_base — Semantic search over embedded documents.

Backend: OpenSearch via LangChain OpenSearchVectorSearch.
Retry policy: max 3 retries on connection errors.
"""

from __future__ import annotations

from typing import Any

import structlog
from langchain_core.tools import tool
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.core.exceptions import ResearchError
from src.integrations.opensearch import get_vector_store
from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


class OpenSearchConnectionError(Exception):
    """Raised when OpenSearch is unreachable."""


@traced_tool("search_knowledge_base")
@retry(
    retry=retry_if_exception_type(OpenSearchConnectionError),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True,
)
async def _search_opensearch(
    query: str,
    vector_store: Any,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Execute similarity search against OpenSearch with retry logic."""
    try:
        docs = await vector_store.asimilarity_search_with_score(query, k=top_k)
        return [
            {
                "content": doc.page_content,
                "metadata": doc.metadata,
                "score": float(score),
            }
            for doc, score in docs
        ]
    except ConnectionError as exc:
        raise OpenSearchConnectionError(f"OpenSearch unreachable: {exc}") from exc


@tool
async def search_knowledge_base(
    query: str,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Search the knowledge base for documents relevant to the query.

    Performs semantic similarity search over embedded documents in OpenSearch.
    Returns top-k relevant chunks with content, metadata, and relevance scores.

    Args:
        query: The search query text.
        top_k: Number of top results to return (default 5).

    Returns:
        List of dicts with content, metadata, and score.
    """
    log = logger.bind(tool="search_knowledge_base", query=query[:100], top_k=top_k)
    log.info("searching_knowledge_base")

    try:
        vector_store = get_vector_store()
        results = await _search_opensearch(query, vector_store, top_k)
        log.info("search_complete", result_count=len(results))
        return results
    except OpenSearchConnectionError as exc:
        log.error("opensearch_connection_failed", error=str(exc))
        raise ResearchError(
            message="Knowledge base search failed after retries",
            code="OPENSEARCH_CONNECTION_ERROR",
            detail={"query": query[:100]},
        ) from exc
    except Exception as exc:
        log.error("search_failed", error=str(exc))
        raise ResearchError(
            message=f"Knowledge base search failed: {exc}",
            code="SEARCH_ERROR",
            detail={"query": query[:100]},
        ) from exc
