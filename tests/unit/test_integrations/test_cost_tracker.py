"""Unit tests for cost tracking integration."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import boto3
import pytest
from moto import mock_aws

from src.integrations.cost_tracker import _calculate_cost, get_session_cost, record_token_usage


@pytest.fixture
def mock_costs_table() -> Any:
    """Create mocked DynamoDB conversation_costs table."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")
        resource.create_table(
            TableName="conversation_costs",
            KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "session_id", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        with patch("src.integrations.cost_tracker.get_dynamodb_client", return_value=resource):
            yield resource


class TestCalculateCost:
    """Tests for cost calculation from token counts."""

    def test_calculate_with_pricing_config(self) -> None:
        mock_settings = MagicMock()
        mock_settings.cost_pricing = {
            "test-model": {"input_per_1k": 0.003, "output_per_1k": 0.015},
        }
        with patch("src.integrations.cost_tracker.get_settings", return_value=mock_settings):
            cost = _calculate_cost("test-model", 1000, 500)
        assert cost == pytest.approx(0.0105, abs=1e-6)

    def test_calculate_unknown_model_returns_zero(self) -> None:
        mock_settings = MagicMock()
        mock_settings.cost_pricing = {}
        with patch("src.integrations.cost_tracker.get_settings", return_value=mock_settings):
            cost = _calculate_cost("unknown-model", 1000, 500)
        assert cost == 0.0


class TestRecordTokenUsage:
    """Tests for DynamoDB atomic cost recording."""

    def test_record_creates_item(self, mock_costs_table: Any) -> None:
        mock_settings = MagicMock()
        mock_settings.cost_pricing = {}
        mock_settings.dynamodb_conversation_costs_table = "conversation_costs"
        with patch("src.integrations.cost_tracker.get_settings", return_value=mock_settings):
            record_token_usage("sess-1", "user-1", "model-a", 100, 50)
        result = get_session_cost("sess-1")
        assert result is not None
        assert result["session_id"] == "sess-1"

    def test_record_increments_counters(self, mock_costs_table: Any) -> None:
        mock_settings = MagicMock()
        mock_settings.cost_pricing = {}
        mock_settings.dynamodb_conversation_costs_table = "conversation_costs"
        with patch("src.integrations.cost_tracker.get_settings", return_value=mock_settings):
            record_token_usage("sess-1", "user-1", "model-a", 100, 50)
            record_token_usage("sess-1", "user-1", "model-a", 200, 100)
        result = get_session_cost("sess-1")
        assert result is not None
        assert int(result["input_tokens"]) == 300
        assert int(result["output_tokens"]) == 150


class TestGetSessionCost:
    """Tests for retrieving session cost data."""

    def test_get_nonexistent_session(self, mock_costs_table: Any) -> None:
        mock_settings = MagicMock()
        mock_settings.dynamodb_conversation_costs_table = "conversation_costs"
        with patch("src.integrations.cost_tracker.get_settings", return_value=mock_settings):
            result = get_session_cost("nonexistent")
        assert result is None
