"""End-to-end tests for the full API stack.

Tests the complete request lifecycle from HTTP request through
agent execution to response, with all services running.
"""

from __future__ import annotations

import pytest


@pytest.mark.e2e
class TestAPIEndToEnd:
    """E2E tests for the Research API.

    Requires: All Docker services + application running.
    Run with: make test-e2e
    """

    @pytest.mark.asyncio
    async def test_supervisor_endpoint_full_flow(self) -> None:
        """Full supervisor flow should return structured analysis with delivery.

        TODO: Implement when full stack is deployed.
        """
        pytest.skip("Requires full stack — run with make test-e2e")

    @pytest.mark.asyncio
    async def test_health_check_with_services(self) -> None:
        """Health check should verify all backend services.

        TODO: Implement when full stack is deployed.
        """
        pytest.skip("Requires full stack — run with make test-e2e")
