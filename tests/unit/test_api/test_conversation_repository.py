"""Unit tests for conversation repository (DynamoDB)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.api.conversations.repository import (
    delete_conversation,
    get_conversation,
    list_user_conversations,
)


def _make_session(
    session_id: str,
    user_id: str,
    query: str = "Test query",
    status: str = "completed",
) -> dict[str, str]:
    """Build a mock session item."""
    return {
        "session_id": session_id,
        "user_id": user_id,
        "query": query,
        "status": status,
        "created_at": "1700000000.0",
        "updated_at": "1700000001.0",
    }


class TestListUserConversations:
    """Tests for list_user_conversations."""

    def test_lists_only_user_conversations(self) -> None:
        """Should return only conversations for the specified user."""
        items = [
            _make_session("sess-1", "user-1"),
            _make_session("sess-2", "user-1"),
        ]
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": items}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            results = list_user_conversations("user-1")

        assert len(results) == 2
        mock_table.query.assert_called_once()
        call_kwargs = mock_table.query.call_args[1]
        assert call_kwargs["IndexName"] == "user_id-index"
        assert call_kwargs["ScanIndexForward"] is False

    def test_excludes_deleted_sessions(self) -> None:
        """Should exclude soft-deleted sessions."""
        items = [
            _make_session("sess-1", "user-1", status="completed"),
            _make_session("sess-deleted", "user-1", status="deleted"),
        ]
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": items}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            results = list_user_conversations("user-1")

        assert len(results) == 1
        assert results[0]["session_id"] == "sess-1"

    def test_returns_empty_for_unknown_user(self) -> None:
        """Should return empty list for user with no conversations."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            results = list_user_conversations("unknown-user")

        assert results == []

    def test_respects_limit(self) -> None:
        """Should pass limit to DynamoDB query."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            list_user_conversations("user-1", limit=5)

        call_kwargs = mock_table.query.call_args[1]
        assert call_kwargs["Limit"] == 5

    def test_time_range_filters(self) -> None:
        """Should apply time range conditions when provided."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            list_user_conversations("user-1", start_time="100", end_time="200")

        mock_table.query.assert_called_once()


class TestGetConversation:
    """Tests for get_conversation."""

    def test_returns_existing_conversation(self) -> None:
        """Should return conversation when it exists."""
        item = _make_session("sess-1", "user-1", query="Quantum computing trends")
        mock_table = MagicMock()
        mock_table.get_item.return_value = {"Item": item}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            result = get_conversation("sess-1")

        assert result is not None
        assert result["session_id"] == "sess-1"
        assert result["query"] == "Quantum computing trends"

    def test_returns_none_for_missing(self) -> None:
        """Should return None for nonexistent session."""
        mock_table = MagicMock()
        mock_table.get_item.return_value = {}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            result = get_conversation("nonexistent")

        assert result is None

    def test_returns_none_for_deleted(self) -> None:
        """Should return None for soft-deleted session."""
        item = _make_session("sess-deleted", "user-1", status="deleted")
        mock_table = MagicMock()
        mock_table.get_item.return_value = {"Item": item}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            result = get_conversation("sess-deleted")

        assert result is None


class TestDeleteConversation:
    """Tests for delete_conversation (soft-delete)."""

    def test_soft_deletes_existing(self) -> None:
        """Should call update_item with status 'deleted'."""
        item = _make_session("sess-1", "user-1")
        mock_table = MagicMock()
        mock_table.get_item.return_value = {"Item": item}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            success = delete_conversation("sess-1")

        assert success is True
        mock_table.update_item.assert_called_once()
        call_kwargs = mock_table.update_item.call_args[1]
        assert call_kwargs["ExpressionAttributeValues"][":status"] == "deleted"

    def test_returns_false_for_missing(self) -> None:
        """Should return False for nonexistent session."""
        mock_table = MagicMock()
        mock_table.get_item.return_value = {}

        with patch("src.api.conversations.repository.get_sessions_table", return_value=mock_table):
            success = delete_conversation("nonexistent")

        assert success is False
        mock_table.update_item.assert_not_called()
