"""Unit tests for DynamoDB user repository with moto."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import boto3
import pytest
from moto import mock_aws

from src.api.auth.repository import create_user, get_user_by_email, get_user_by_id


@pytest.fixture
def mock_users_table() -> Any:
    """Create a mocked DynamoDB users table."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")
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
        with patch("src.api.auth.repository.get_dynamodb_client", return_value=resource):
            yield resource


class TestUserRepository:
    """Tests for DynamoDB user CRUD operations."""

    def test_create_user(self, mock_users_table: Any) -> None:
        user = create_user("u1", "test@example.com", "$2b$hash")
        assert user["user_id"] == "u1"
        assert user["email"] == "test@example.com"

    def test_get_user_by_email_found(self, mock_users_table: Any) -> None:
        create_user("u1", "test@example.com", "$2b$hash")
        found = get_user_by_email("test@example.com")
        assert found is not None
        assert found["user_id"] == "u1"

    def test_get_user_by_email_not_found(self, mock_users_table: Any) -> None:
        result = get_user_by_email("nonexistent@example.com")
        assert result is None

    def test_get_user_by_id_found(self, mock_users_table: Any) -> None:
        create_user("u1", "test@example.com", "$2b$hash")
        found = get_user_by_id("u1")
        assert found is not None
        assert found["email"] == "test@example.com"

    def test_get_user_by_id_not_found(self, mock_users_table: Any) -> None:
        result = get_user_by_id("nonexistent")
        assert result is None
