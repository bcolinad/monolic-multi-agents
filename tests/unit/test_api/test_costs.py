"""Unit tests for cost history API endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.auth.dependencies import get_current_user
from src.app import app

_MOCK_USER: dict[str, Any] = {"user_id": "test-user", "email": "test@example.com"}


@pytest.fixture
async def auth_client() -> AsyncIterator[AsyncClient]:
    """Provide an AsyncClient with auth dependency overridden."""

    async def _fake_user() -> dict[str, Any]:
        return _MOCK_USER

    app.dependency_overrides[get_current_user] = _fake_user
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": "Bearer fake-token"},
    ) as client:
        yield client
    app.dependency_overrides.pop(get_current_user, None)


def _mock_cost_record(
    session_id: str,
    user_id: str = "test-user",
    model_id: str = "us.anthropic.claude-sonnet-4-20250514-v1:0",
    *,
    latency_ms: int | None = None,
) -> dict[str, Any]:
    """Return a mock cost record dict."""
    item: dict[str, Any] = {
        "session_id": session_id,
        "user_id": user_id,
        "model_id": model_id,
        "input_tokens": 100,
        "output_tokens": 50,
        "total_cost": Decimal("0.001"),
        "invocation_count": 1,
        "created_at": "1700000000.0",
        "updated_at": "1700000001.0",
    }
    if latency_ms is not None:
        item["latency_ms"] = latency_ms
    return item


class TestListCosts:
    """Tests for GET /api/v1/costs."""

    @pytest.mark.asyncio
    async def test_list_returns_200(self, auth_client: AsyncClient) -> None:
        """Should return 200 with cost list."""
        mock_items = [_mock_cost_record("sess-1"), _mock_cost_record("sess-2")]

        with patch(
            "src.api.routes.costs.list_user_costs",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/costs")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        assert len(data["costs"]) == 2

    @pytest.mark.asyncio
    async def test_list_empty(self, auth_client: AsyncClient) -> None:
        """Should return empty list when no cost records exist."""
        with patch(
            "src.api.routes.costs.list_user_costs",
            return_value=[],
        ):
            response = await auth_client.get("/api/v1/costs")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0
        assert data["costs"] == []

    @pytest.mark.asyncio
    async def test_list_with_time_filters(self, auth_client: AsyncClient) -> None:
        """Should pass time filters to repository."""
        with patch(
            "src.api.routes.costs.list_user_costs",
            return_value=[],
        ) as mock_list:
            await auth_client.get(
                "/api/v1/costs",
                params={"start_time": "1700000000", "end_time": "1700100000"},
            )

        mock_list.assert_called_once()
        call_kwargs = mock_list.call_args
        assert call_kwargs.kwargs["start_time"] == "1700000000"
        assert call_kwargs.kwargs["end_time"] == "1700100000"


class TestGetCostSummary:
    """Tests for GET /api/v1/costs/summary."""

    @pytest.mark.asyncio
    async def test_summary_returns_200(self, auth_client: AsyncClient) -> None:
        """Should return 200 with aggregated summary."""
        mock_summary = {
            "user_id": "test-user",
            "total_input_tokens": 300,
            "total_output_tokens": 150,
            "total_cost": 0.003,
            "total_invocations": 5,
            "total_sessions": 2,
            "by_model": [
                {
                    "model_id": "model-a",
                    "input_tokens": 300,
                    "output_tokens": 150,
                    "total_cost": 0.003,
                    "invocation_count": 5,
                    "session_count": 2,
                },
            ],
        }

        with patch(
            "src.api.routes.costs.get_user_cost_summary",
            return_value=mock_summary,
        ):
            response = await auth_client.get("/api/v1/costs/summary")

        assert response.status_code == 200
        data = response.json()
        assert data["total_input_tokens"] == 300
        assert data["total_sessions"] == 2
        assert len(data["by_model"]) == 1
        assert data["by_model"][0]["model_id"] == "model-a"

    @pytest.mark.asyncio
    async def test_summary_empty(self, auth_client: AsyncClient) -> None:
        """Should return zeroed summary when no cost records exist."""
        mock_summary = {
            "user_id": "test-user",
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_cost": 0.0,
            "total_invocations": 0,
            "total_sessions": 0,
            "by_model": [],
        }

        with patch(
            "src.api.routes.costs.get_user_cost_summary",
            return_value=mock_summary,
        ):
            response = await auth_client.get("/api/v1/costs/summary")

        assert response.status_code == 200
        data = response.json()
        assert data["total_sessions"] == 0
        assert data["by_model"] == []

    @pytest.mark.asyncio
    async def test_summary_with_time_filters(self, auth_client: AsyncClient) -> None:
        """Should pass time filters to repository."""
        mock_summary = {
            "user_id": "test-user",
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_cost": 0.0,
            "total_invocations": 0,
            "total_sessions": 0,
            "by_model": [],
        }

        with patch(
            "src.api.routes.costs.get_user_cost_summary",
            return_value=mock_summary,
        ) as mock_fn:
            await auth_client.get(
                "/api/v1/costs/summary",
                params={"start_time": "1700000000", "end_time": "1700100000"},
            )

        mock_fn.assert_called_once()
        call_kwargs = mock_fn.call_args
        assert call_kwargs.kwargs["start_time"] == "1700000000"
        assert call_kwargs.kwargs["end_time"] == "1700100000"


class TestGetSessionCost:
    """Tests for GET /api/v1/costs/{session_id}."""

    @pytest.mark.asyncio
    async def test_get_existing_cost(self, auth_client: AsyncClient) -> None:
        """Should return 200 for existing cost record owned by user."""
        record = _mock_cost_record("sess-1", user_id="test-user")

        with patch(
            "src.api.routes.costs.get_session_cost",
            return_value=record,
        ):
            response = await auth_client.get("/api/v1/costs/sess-1")

        assert response.status_code == 200
        assert response.json()["session_id"] == "sess-1"

    @pytest.mark.asyncio
    async def test_get_nonexistent_returns_404(self, auth_client: AsyncClient) -> None:
        """Should return 404 for nonexistent cost record."""
        with patch(
            "src.api.routes.costs.get_session_cost",
            return_value=None,
        ):
            response = await auth_client.get("/api/v1/costs/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_other_users_cost_returns_403(self, auth_client: AsyncClient) -> None:
        """Should return 403 when trying to access another user's cost record."""
        record = _mock_cost_record("sess-1", user_id="other-user")

        with patch(
            "src.api.routes.costs.get_session_cost",
            return_value=record,
        ):
            response = await auth_client.get("/api/v1/costs/sess-1")

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_get_cost_includes_latency_ms(self, auth_client: AsyncClient) -> None:
        """Should include latency_ms when present in cost record."""
        record = _mock_cost_record("sess-1", latency_ms=3456)

        with patch(
            "src.api.routes.costs.get_session_cost",
            return_value=record,
        ):
            response = await auth_client.get("/api/v1/costs/sess-1")

        assert response.status_code == 200
        assert response.json()["latency_ms"] == 3456

    @pytest.mark.asyncio
    async def test_get_cost_latency_ms_defaults_to_null(self, auth_client: AsyncClient) -> None:
        """Should default latency_ms to null for records without it."""
        record = _mock_cost_record("sess-1")

        with patch(
            "src.api.routes.costs.get_session_cost",
            return_value=record,
        ):
            response = await auth_client.get("/api/v1/costs/sess-1")

        assert response.status_code == 200
        assert response.json()["latency_ms"] is None

    @pytest.mark.asyncio
    async def test_list_includes_latency_ms(self, auth_client: AsyncClient) -> None:
        """Should include latency_ms in list items when present."""
        mock_items = [_mock_cost_record("sess-1", latency_ms=1234)]

        with patch(
            "src.api.routes.costs.list_user_costs",
            return_value=mock_items,
        ):
            response = await auth_client.get("/api/v1/costs")

        assert response.status_code == 200
        assert response.json()["costs"][0]["latency_ms"] == 1234

    @pytest.mark.asyncio
    async def test_list_ignores_extra_dynamodb_fields(self, auth_client: AsyncClient) -> None:
        """Should not break when DynamoDB item has extra keys."""
        record = _mock_cost_record("sess-1")
        record["extra_field"] = "should be ignored"

        with patch(
            "src.api.routes.costs.list_user_costs",
            return_value=[record],
        ):
            response = await auth_client.get("/api/v1/costs")

        assert response.status_code == 200
        assert "extra_field" not in response.json()["costs"][0]
