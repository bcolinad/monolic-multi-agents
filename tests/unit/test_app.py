"""Unit tests for the FastAPI application and middleware."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app


class TestApp:
    """Tests for the FastAPI application setup."""

    @pytest.mark.asyncio
    async def test_app_has_routes(self) -> None:
        """App should have health and research routes registered."""
        route_paths = [route.path for route in app.routes]
        assert "/health" in route_paths
        assert "/api/v1/agents/brain" in route_paths

    @pytest.mark.asyncio
    async def test_docs_endpoint(self) -> None:
        """Swagger docs should be accessible."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/docs")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_openapi_json(self) -> None:
        """OpenAPI schema should be generated."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert data["info"]["title"] == "Research Analyst Agent"
        assert data["info"]["version"] == "1.0.0"


class TestErrorHandlerMiddleware:
    """Tests for global error handling middleware."""

    @pytest.mark.asyncio
    async def test_not_found_returns_structured_error(self) -> None:
        """404 should return structured JSON error."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/nonexistent")
        assert response.status_code == 404
        data = response.json()
        assert "error" in data
        assert "code" in data

    @pytest.mark.asyncio
    async def test_method_not_allowed(self) -> None:
        """Wrong HTTP method should return structured error."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.delete("/health")
        assert response.status_code == 405
