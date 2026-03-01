"""Integration tests for the full agent flow.

These tests require Docker services (LocalStack, Redis, OpenSearch)
running via `docker compose -f docker/docker-compose.yml up -d`.
"""

from __future__ import annotations

import pytest


@pytest.mark.integration
class TestAgentFlow:
    """Integration tests for the agent graph flow.

    Requires: LocalStack, Redis, OpenSearch running via Docker.
    Run with: make test-integration
    """

    @pytest.mark.asyncio
    async def test_full_graph_execution(self) -> None:
        """Full graph should execute from intake to deliver.

        TODO: Implement when Docker services are available.
        """
        pytest.skip("Requires Docker services — run with make test-integration")

    @pytest.mark.asyncio
    async def test_dynamodb_checkpointer_persistence(self) -> None:
        """Checkpointer should persist state across invocations.

        TODO: Implement with LocalStack DynamoDB.
        """
        pytest.skip("Requires Docker services — run with make test-integration")

    @pytest.mark.asyncio
    async def test_redis_temporal_facts_roundtrip(self) -> None:
        """Store and query temporal facts via real Redis.

        TODO: Implement with Docker Redis.
        """
        pytest.skip("Requires Docker services — run with make test-integration")

    @pytest.mark.asyncio
    async def test_opensearch_indexing_and_retrieval(self) -> None:
        """Index and retrieve documents via real OpenSearch.

        TODO: Implement with Docker OpenSearch.
        """
        pytest.skip("Requires Docker services — run with make test-integration")
