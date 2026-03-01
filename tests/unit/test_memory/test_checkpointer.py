"""Unit tests for DynamoDB checkpointer and session management."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

from src.memory.checkpointer import save_session_metadata, update_session_status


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
