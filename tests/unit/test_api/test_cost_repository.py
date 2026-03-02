"""Unit tests for cost repository functions in cost_tracker.py."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

from src.integrations.cost_tracker import get_user_cost_summary, list_user_costs


def _make_cost_record(
    session_id: str,
    user_id: str = "user-1",
    model_id: str = "us.anthropic.claude-sonnet-4-20250514-v1:0",
    input_tokens: int = 100,
    output_tokens: int = 50,
    total_cost: Decimal = Decimal("0.001"),
    invocation_count: int = 1,
) -> dict:
    """Build a mock cost record dict."""
    return {
        "session_id": session_id,
        "user_id": user_id,
        "model_id": model_id,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_cost": total_cost,
        "invocation_count": invocation_count,
        "created_at": "1700000000.0",
        "updated_at": "1700000001.0",
    }


class TestListUserCosts:
    """Tests for list_user_costs."""

    def test_returns_user_costs(self) -> None:
        """Should return cost records for the specified user."""
        items = [_make_cost_record("sess-1"), _make_cost_record("sess-2")]
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": items}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            results = list_user_costs("user-1")

        assert len(results) == 2
        mock_table.query.assert_called_once()
        call_kwargs = mock_table.query.call_args[1]
        assert call_kwargs["IndexName"] == "user_id-created_at-index"
        assert call_kwargs["ScanIndexForward"] is False

    def test_returns_empty_for_unknown_user(self) -> None:
        """Should return empty list for user with no cost records."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            results = list_user_costs("unknown-user")

        assert results == []

    def test_respects_limit(self) -> None:
        """Should pass limit to DynamoDB query."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            list_user_costs("user-1", limit=5)

        call_kwargs = mock_table.query.call_args[1]
        assert call_kwargs["Limit"] == 5

    def test_time_range_filters(self) -> None:
        """Should apply time range conditions when provided."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            list_user_costs("user-1", start_time="100", end_time="200")

        mock_table.query.assert_called_once()

    def test_start_time_only(self) -> None:
        """Should apply only start_time filter when end_time is None."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            list_user_costs("user-1", start_time="100")

        mock_table.query.assert_called_once()

    def test_end_time_only(self) -> None:
        """Should apply only end_time filter when start_time is None."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            list_user_costs("user-1", end_time="200")

        mock_table.query.assert_called_once()

    def test_returns_empty_on_client_error(self) -> None:
        """Should return empty list on DynamoDB ClientError."""
        from botocore.exceptions import ClientError

        mock_table = MagicMock()
        mock_table.query.side_effect = ClientError(
            {"Error": {"Code": "500", "Message": "Internal"}},
            "Query",
        )

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            results = list_user_costs("user-1")

        assert results == []


class TestGetUserCostSummary:
    """Tests for get_user_cost_summary."""

    def test_aggregates_totals(self) -> None:
        """Should correctly aggregate totals across sessions."""
        items = [
            _make_cost_record(
                "sess-1",
                input_tokens=100,
                output_tokens=50,
                total_cost=Decimal("0.001"),
                invocation_count=2,
            ),
            _make_cost_record(
                "sess-2",
                input_tokens=200,
                output_tokens=100,
                total_cost=Decimal("0.002"),
                invocation_count=3,
            ),
        ]
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": items}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            summary = get_user_cost_summary("user-1")

        assert summary["user_id"] == "user-1"
        assert summary["total_input_tokens"] == 300
        assert summary["total_output_tokens"] == 150
        assert summary["total_cost"] == 0.003
        assert summary["total_invocations"] == 5
        assert summary["total_sessions"] == 2

    def test_per_model_breakdown(self) -> None:
        """Should group costs by model_id."""
        items = [
            _make_cost_record(
                "sess-1",
                model_id="model-a",
                input_tokens=100,
                output_tokens=50,
                total_cost=Decimal("0.001"),
            ),
            _make_cost_record(
                "sess-2",
                model_id="model-b",
                input_tokens=200,
                output_tokens=100,
                total_cost=Decimal("0.002"),
            ),
            _make_cost_record(
                "sess-3",
                model_id="model-a",
                input_tokens=150,
                output_tokens=75,
                total_cost=Decimal("0.0015"),
            ),
        ]
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": items}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            summary = get_user_cost_summary("user-1")

        by_model = {m["model_id"]: m for m in summary["by_model"]}
        assert len(by_model) == 2

        assert by_model["model-a"]["input_tokens"] == 250
        assert by_model["model-a"]["output_tokens"] == 125
        assert by_model["model-a"]["session_count"] == 2

        assert by_model["model-b"]["input_tokens"] == 200
        assert by_model["model-b"]["output_tokens"] == 100
        assert by_model["model-b"]["session_count"] == 1

    def test_empty_results(self) -> None:
        """Should return zeroed summary when user has no cost records."""
        mock_table = MagicMock()
        mock_table.query.return_value = {"Items": []}

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            summary = get_user_cost_summary("user-1")

        assert summary["total_input_tokens"] == 0
        assert summary["total_output_tokens"] == 0
        assert summary["total_cost"] == 0.0
        assert summary["total_invocations"] == 0
        assert summary["total_sessions"] == 0
        assert summary["by_model"] == []

    def test_paginates_through_all_results(self) -> None:
        """Should follow DynamoDB pagination to aggregate all records."""
        page1_items = [_make_cost_record("sess-1", input_tokens=100, output_tokens=50, total_cost=Decimal("0.001"))]
        page2_items = [_make_cost_record("sess-2", input_tokens=200, output_tokens=100, total_cost=Decimal("0.002"))]

        mock_table = MagicMock()
        mock_table.query.side_effect = [
            {"Items": page1_items, "LastEvaluatedKey": {"session_id": "sess-1"}},
            {"Items": page2_items},
        ]

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            summary = get_user_cost_summary("user-1")

        assert summary["total_sessions"] == 2
        assert summary["total_input_tokens"] == 300
        assert mock_table.query.call_count == 2

    def test_returns_zeroed_on_client_error(self) -> None:
        """Should return zeroed summary on DynamoDB ClientError."""
        from botocore.exceptions import ClientError

        mock_table = MagicMock()
        mock_table.query.side_effect = ClientError(
            {"Error": {"Code": "500", "Message": "Internal"}},
            "Query",
        )

        with patch("src.integrations.cost_tracker._get_costs_table", return_value=mock_table):
            summary = get_user_cost_summary("user-1")

        assert summary["total_sessions"] == 0
        assert summary["total_cost"] == 0.0
