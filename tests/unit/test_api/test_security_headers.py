"""Unit tests for security response headers middleware."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app
from src.config import Settings


class TestSecurityHeaders:
    """Tests for the SecurityHeadersMiddleware."""

    @pytest.mark.asyncio
    async def test_security_headers_present(self) -> None:
        """All security headers should be present on responses."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["x-xss-protection"] == "1; mode=block"
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "permissions-policy" in response.headers

    @pytest.mark.asyncio
    async def test_hsts_absent_in_non_production(self) -> None:
        """HSTS header should NOT be present in local/staging environments."""
        settings = Settings(app_env="local", _env_file=None)  # type: ignore[call-arg]
        with patch("src.api.middleware.security_headers.get_settings", return_value=settings):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/health")

        assert "strict-transport-security" not in response.headers

    @pytest.mark.asyncio
    async def test_hsts_present_in_production(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """HSTS header should be present in production environment."""
        monkeypatch.delenv("OPENSEARCH_PASSWORD", raising=False)
        settings = Settings(
            app_env="production",
            langsmith_api_key="test-key",
            api_key="test-key",
            _env_file=None,  # type: ignore[call-arg]
        )
        with patch("src.api.middleware.security_headers.get_settings", return_value=settings):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/health")

        assert "strict-transport-security" in response.headers
