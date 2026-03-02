"""Shared test fixtures for all test levels.

Provides moto AWS mocks, fakeredis, and common test data.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import boto3
import fakeredis.aioredis
import pytest
from moto import mock_aws

from src.config import Settings


# ── OTel disable (autouse) ────────────────────────────
@pytest.fixture(autouse=True)
def _disable_otel_in_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    """Disable OpenTelemetry in all tests by default."""
    monkeypatch.setenv("OTEL_ENABLED", "false")


# ── Settings fixtures ─────────────────────────────────
@pytest.fixture
def test_settings() -> Settings:
    """Return test settings with local defaults."""
    return Settings(
        app_env="local",
        app_debug=True,
        app_log_level="DEBUG",
        aws_region="us-east-1",
        aws_endpoint_url="http://localhost:4566",
        redis_url="redis://localhost:6379/0",
        opensearch_endpoint="http://localhost:9200",
        opensearch_password="test-password",
        langsmith_api_key="",
        langsmith_tracing=False,
        otel_enabled=False,
        api_key="",
        api_rate_limit_research=10,
        api_rate_limit_models=30,
        allowed_model_ids_raw="",
    )


# ── DynamoDB fixtures (moto) ─────────────────────────
@pytest.fixture
def mock_dynamodb() -> Any:
    """Provide mocked DynamoDB with all required tables."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")

        # agent_sessions
        resource.create_table(
            TableName="agent_sessions",
            KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "session_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "user_id-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # langgraph_checkpoints
        resource.create_table(
            TableName="langgraph_checkpoints",
            KeySchema=[
                {"AttributeName": "thread_id", "KeyType": "HASH"},
                {"AttributeName": "checkpoint_id", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "thread_id", "AttributeType": "S"},
                {"AttributeName": "checkpoint_id", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # langgraph_checkpoint_writes
        resource.create_table(
            TableName="langgraph_checkpoint_writes",
            KeySchema=[
                {"AttributeName": "thread_id", "KeyType": "HASH"},
                {"AttributeName": "write_id", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "thread_id", "AttributeType": "S"},
                {"AttributeName": "write_id", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # users
        resource.create_table(
            TableName="users",
            KeySchema=[{"AttributeName": "user_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "email", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "email-index",
                    "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # conversation_costs
        resource.create_table(
            TableName="conversation_costs",
            KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "session_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "user_id-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # usage_summary
        resource.create_table(
            TableName="usage_summary",
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # memory_store
        resource.create_table(
            TableName="memory_store",
            KeySchema=[
                {"AttributeName": "namespace", "KeyType": "HASH"},
                {"AttributeName": "key", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "namespace", "AttributeType": "S"},
                {"AttributeName": "key", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # evaluation_records
        resource.create_table(
            TableName="evaluation_records",
            KeySchema=[{"AttributeName": "evaluation_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "evaluation_id", "AttributeType": "S"},
                {"AttributeName": "session_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "session_id-index",
                    "KeySchema": [{"AttributeName": "session_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "user_id-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "created_at-index",
                    "KeySchema": [{"AttributeName": "created_at", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # analysis_reports
        resource.create_table(
            TableName="analysis_reports",
            KeySchema=[{"AttributeName": "report_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "report_id", "AttributeType": "S"},
                {"AttributeName": "prompt_name", "AttributeType": "S"},
                {"AttributeName": "report_type", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "prompt_name-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "prompt_name", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "report_type-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "report_type", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # prompt_proposals
        resource.create_table(
            TableName="prompt_proposals",
            KeySchema=[{"AttributeName": "proposal_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "proposal_id", "AttributeType": "S"},
                {"AttributeName": "prompt_name", "AttributeType": "S"},
                {"AttributeName": "review_status", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "prompt_name-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "prompt_name", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "review_status-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "review_status", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        # agent_execution_logs
        resource.create_table(
            TableName="agent_execution_logs",
            KeySchema=[{"AttributeName": "log_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "log_id", "AttributeType": "S"},
                {"AttributeName": "session_id", "AttributeType": "S"},
                {"AttributeName": "agent_name", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "session_id-index",
                    "KeySchema": [{"AttributeName": "session_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "agent_name-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "agent_name", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        yield resource


# ── Redis fixtures (fakeredis) ────────────────────────
@pytest.fixture
async def fake_redis() -> AsyncIterator[fakeredis.aioredis.FakeRedis]:
    """Provide a fakeredis async client."""
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.aclose()


@pytest.fixture
async def fake_redis_with_facts(
    fake_redis: fakeredis.aioredis.FakeRedis,
) -> fakeredis.aioredis.FakeRedis:
    """Provide fakeredis pre-loaded with temporal facts."""
    facts = [
        {
            "entity": "AAPL",
            "attribute": "market_cap",
            "value": "3.0T",
            "valid_from": 1700000000.0,
            "recorded_at": 1700000001.0,
            "source": "test",
        },
        {
            "entity": "AAPL",
            "attribute": "market_cap",
            "value": "3.2T",
            "valid_from": 1705000000.0,
            "recorded_at": 1705000001.0,
            "source": "test",
        },
    ]
    for fact in facts:
        await fake_redis.zadd(
            "facts:AAPL",
            {json.dumps(fact, default=str): fact["valid_from"]},
        )
    return fake_redis


# ── Mock LLM fixture ─────────────────────────────────
@pytest.fixture
def mock_llm() -> MagicMock:
    """Provide a mocked LLM that returns deterministic responses.

    Sets both ``ainvoke`` and ``return_value`` so the mock works whether
    called via ``llm.ainvoke(...)`` or ``llm(...)`` (RunnableLambda wrapping).
    """
    llm = MagicMock()
    response = MagicMock()
    response.content = json.dumps(
        {
            "summary": "Test analysis summary",
            "key_findings": ["Finding 1", "Finding 2"],
            "temporal_changes": [],
            "confidence": 0.85,
            "sources": [{"title": "Test Source", "snippet": "Test snippet", "relevance_score": 0.9}],
            "needs_more_info": False,
        }
    )
    llm.ainvoke = AsyncMock(return_value=response)
    llm.return_value = response
    return llm


# ── Mock OpenSearch fixture ───────────────────────────
@pytest.fixture
def mock_vector_store() -> MagicMock:
    """Provide a mocked OpenSearchVectorSearch."""
    store = MagicMock()
    mock_doc = MagicMock()
    mock_doc.page_content = "Test document content about quantum computing."
    mock_doc.metadata = {"source": "test", "page": 1}
    store.asimilarity_search_with_score = AsyncMock(return_value=[(mock_doc, 0.95)])
    return store


# ── Sample data fixtures ──────────────────────────────
@pytest.fixture
def sample_agent_state() -> dict[str, Any]:
    """Provide a sample initial agent state for testing."""
    return {
        "messages": [],
        "query": "What are the latest developments in quantum computing?",
        "topic": "",
        "user_id": "test-user-123",
        "session_id": "test-session-456",
        "llm_client_type": "bedrock",
        "llm_client_model_id": "",
        "llm_client_model_fallback_id": None,
        "retrieved_context": [],
        "temporal_facts": [],
        "user_context": {},
        "research_plan": {},
        "analysis": "",
        "analysis_feedback": "",
        "result": {},
        "error": None,
        "needs_more_info": False,
        "iteration": 0,
        "max_iterations": 3,
    }


@pytest.fixture
def sample_analysis_result() -> dict[str, Any]:
    """Provide a sample AnalysisResult dict."""
    return {
        "summary": "Quantum computing has made significant advances in 2025-2026.",
        "key_findings": [
            "IBM achieved 1000+ qubit processor",
            "Error correction improved 10x",
        ],
        "temporal_changes": [
            {
                "entity": "IBM Quantum",
                "attribute": "qubit_count",
                "old_value": "433",
                "new_value": "1121",
                "valid_from": "2025-12-01T00:00:00",
                "source": "IBM Research",
            }
        ],
        "confidence": 0.85,
        "sources": [
            {"title": "IBM Quantum Roadmap", "snippet": "1121 qubit Condor processor", "relevance_score": 0.95}
        ],
        "topic": "quantum computing",
    }
