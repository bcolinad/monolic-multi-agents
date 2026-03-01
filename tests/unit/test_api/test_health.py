"""Unit tests for health check endpoint."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app


class TestHealthEndpoint:
    """Tests for GET /health."""

    @pytest.mark.asyncio
    async def test_health_check_returns_200(self) -> None:
        """Health check should return 200 with status info."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "1.0.0"
        assert "environment" in data

    @pytest.mark.asyncio
    async def test_health_check_shows_environment(self) -> None:
        """Health check should reflect current environment."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

        data = response.json()
        assert data["environment"] in ("local", "staging", "production")
