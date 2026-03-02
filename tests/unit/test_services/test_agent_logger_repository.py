"""Unit tests for agent_logger_repository."""

from __future__ import annotations

from typing import Any

import pytest
from moto import mock_aws

from src.services.agent_logger_repository import (
    list_logs_by_agent,
    list_logs_by_session,
    reset_table_resource,
    save_agent_log,
)


@pytest.fixture(autouse=True)
def _reset_table() -> None:
    reset_table_resource()


def _make_log(
    log_id: str = "log-1",
    session_id: str = "sess-1",
    agent_name: str = "brain",
    created_at: str = "2026-03-01T00:00:00Z",
) -> dict[str, Any]:
    return {
        "log_id": log_id,
        "session_id": session_id,
        "agent_name": agent_name,
        "created_at": created_at,
        "user_id": "user-1",
        "input_summary": "test input",
        "output_summary": "test output",
        "duration_ms": 1000,
        "estimated_cost": "0.05",
        "input_tokens": 100,
        "output_tokens": 50,
        "status": "success",
    }


@mock_aws
class TestAgentLoggerRepository:
    """Tests for DynamoDB agent log operations."""

    @pytest.fixture(autouse=True)
    def _create_table(self, mock_dynamodb: Any) -> None:
        mock_dynamodb.create_table(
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
        reset_table_resource()

    def test_save_and_list_by_session(self) -> None:
        log1 = _make_log(log_id="log-1", session_id="sess-1")
        log2 = _make_log(log_id="log-2", session_id="sess-1")
        log3 = _make_log(log_id="log-3", session_id="sess-2")

        save_agent_log(log1)
        save_agent_log(log2)
        save_agent_log(log3)

        results = list_logs_by_session("sess-1")
        assert len(results) == 2

    def test_list_by_agent(self) -> None:
        save_agent_log(_make_log(log_id="log-1", agent_name="brain"))
        save_agent_log(_make_log(log_id="log-2", agent_name="voice"))
        save_agent_log(_make_log(log_id="log-3", agent_name="brain", created_at="2026-03-01T01:00:00Z"))

        results = list_logs_by_agent("brain")
        assert len(results) == 2

    def test_list_by_session_empty(self) -> None:
        results = list_logs_by_session("nonexistent")
        assert results == []
