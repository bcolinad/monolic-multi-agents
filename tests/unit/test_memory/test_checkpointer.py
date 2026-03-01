"""Unit tests for DynamoDB checkpointer and session management."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest

from src.memory.checkpointer import (
    _prepare_for_dynamodb,
    save_session_metadata,
    save_session_result,
    update_session_status,
)


class TestPrepareForDynamodb:
    """Tests for the _prepare_for_dynamodb helper."""

    def test_converts_float_to_decimal(self) -> None:
        assert _prepare_for_dynamodb(3.14) == Decimal("3.14")

    def test_converts_nested_dict(self) -> None:
        result = _prepare_for_dynamodb({"confidence": 0.85, "name": "test"})
        assert result == {"confidence": Decimal("0.85"), "name": "test"}

    def test_converts_nested_list(self) -> None:
        result = _prepare_for_dynamodb([1.1, 2.2])
        assert result == [Decimal("1.1"), Decimal("2.2")]

    def test_passthrough_non_float(self) -> None:
        assert _prepare_for_dynamodb(42) == 42
        assert _prepare_for_dynamodb("hello") == "hello"
        assert _prepare_for_dynamodb(None) is None


class TestSessionManagement:
    """Tests for session metadata operations in DynamoDB."""

    @pytest.mark.asyncio
    async def test_save_session_metadata(self, mock_dynamodb: Any) -> None:
        """Should save session metadata to DynamoDB."""
        with patch("src.memory.checkpointer.get_dynamodb_client", return_value=mock_dynamodb):
            with patch("src.memory.checkpointer.get_settings") as mock_settings:
                mock_settings.return_value.dynamodb_sessions_table = "agent_sessions"
                await save_session_metadata(
                    session_id="sess-001",
                    user_id="user-123",
                    query="test query",
                    status="in_progress",
                )

        table = mock_dynamodb.Table("agent_sessions")
        result = table.get_item(Key={"session_id": "sess-001"})
        assert result["Item"]["user_id"] == "user-123"
        assert result["Item"]["query"] == "test query"
        assert result["Item"]["status"] == "in_progress"

    @pytest.mark.asyncio
    async def test_save_session_metadata_with_llm_fields(self, mock_dynamodb: Any) -> None:
        """Should store llm_client_type and llm_client_model_id when provided."""
        with patch("src.memory.checkpointer.get_dynamodb_client", return_value=mock_dynamodb):
            with patch("src.memory.checkpointer.get_settings") as mock_settings:
                mock_settings.return_value.dynamodb_sessions_table = "agent_sessions"
                await save_session_metadata(
                    session_id="sess-003",
                    user_id="user-789",
                    query="llm test",
                    llm_client_type="bedrock",
                    llm_client_model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
                )

        table = mock_dynamodb.Table("agent_sessions")
        result = table.get_item(Key={"session_id": "sess-003"})
        assert result["Item"]["llm_client_type"] == "bedrock"
        assert result["Item"]["llm_client_model_id"] == "us.anthropic.claude-sonnet-4-20250514-v1:0"

    @pytest.mark.asyncio
    async def test_save_session_metadata_without_llm_fields(self, mock_dynamodb: Any) -> None:
        """Should not include llm fields when not provided (backward compat)."""
        with patch("src.memory.checkpointer.get_dynamodb_client", return_value=mock_dynamodb):
            with patch("src.memory.checkpointer.get_settings") as mock_settings:
                mock_settings.return_value.dynamodb_sessions_table = "agent_sessions"
                await save_session_metadata(
                    session_id="sess-004",
                    user_id="user-000",
                    query="legacy test",
                )

        table = mock_dynamodb.Table("agent_sessions")
        result = table.get_item(Key={"session_id": "sess-004"})
        assert "llm_client_type" not in result["Item"]
        assert "llm_client_model_id" not in result["Item"]

    @pytest.mark.asyncio
    async def test_update_session_status(self, mock_dynamodb: Any) -> None:
        """Should update session status in DynamoDB."""
        # First save a session
        table = mock_dynamodb.Table("agent_sessions")
        table.put_item(
            Item={
                "session_id": "sess-002",
                "user_id": "user-456",
                "query": "test",
                "status": "in_progress",
                "created_at": "100.0",
                "updated_at": "100.0",
            }
        )

        with patch("src.memory.checkpointer.get_dynamodb_client", return_value=mock_dynamodb):
            with patch("src.memory.checkpointer.get_settings") as mock_settings:
                mock_settings.return_value.dynamodb_sessions_table = "agent_sessions"
                await update_session_status("sess-002", "completed")

        result = table.get_item(Key={"session_id": "sess-002"})
        assert result["Item"]["status"] == "completed"

    @pytest.mark.asyncio
    async def test_save_session_result(self, mock_dynamodb: Any) -> None:
        """Should persist the result dict onto the agent_sessions item."""
        table = mock_dynamodb.Table("agent_sessions")
        table.put_item(
            Item={
                "session_id": "sess-005",
                "user_id": "user-111",
                "query": "result test",
                "status": "completed",
                "created_at": "200.0",
                "updated_at": "200.0",
            }
        )

        result_dict = {
            "summary": "Test summary",
            "key_findings": ["Finding 1"],
            "temporal_changes": [],
            "confidence": 0.85,
            "sources": [],
            "topic": "test",
            "generated_at": "2026-01-01T00:00:00",
        }

        with patch("src.memory.checkpointer.get_dynamodb_client", return_value=mock_dynamodb):
            with patch("src.memory.checkpointer.get_settings") as mock_settings:
                mock_settings.return_value.dynamodb_sessions_table = "agent_sessions"
                await save_session_result("sess-005", result_dict)

        item = table.get_item(Key={"session_id": "sess-005"})["Item"]
        assert item["result"]["summary"] == "Test summary"
        assert item["result"]["key_findings"] == ["Finding 1"]
        # Floats should be converted to Decimal
        assert item["result"]["confidence"] == Decimal("0.85")
