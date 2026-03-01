"""Unit tests for Self-Improvement API endpoints."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import app


class TestEvaluationEndpoints:
    """Tests for /api/v1/self-improvement/evaluations endpoints."""

    @pytest.mark.asyncio
    async def test_list_evaluations_empty(self) -> None:
        """Should return empty list when no evaluations exist."""
        with patch(
            "src.api.routes.self_improvement.list_evaluations",
            return_value=[],
        ):
            # We need to mock at the import location inside the endpoint
            pass

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/self-improvement/evaluations")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0
        assert data["evaluations"] == []

    @pytest.mark.asyncio
    async def test_get_evaluation_not_found(self) -> None:
        """Should return 404 for nonexistent evaluation."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/self-improvement/evaluations/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_trigger_evaluation_missing_session(self) -> None:
        """Should return 422 for missing session_id."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/self-improvement/evaluations/trigger",
                json={},
            )

        assert response.status_code == 422


class TestAnalysisEndpoints:
    """Tests for /api/v1/self-improvement/analysis endpoints."""

    @pytest.mark.asyncio
    async def test_generate_report(self) -> None:
        """Should generate and return an analysis report."""
        mock_report = {
            "report_id": "r-001",
            "report_type": "on_demand",
            "time_window_start": "2026-01-14T12:00:00Z",
            "time_window_end": "2026-01-15T12:00:00Z",
            "evaluation_count": 10,
            "prompt_name": "research_system",
            "avg_relevancy": "0.8",
            "avg_faithfulness": "0.9",
            "avg_hallucination": "0.1",
            "avg_confidence": "0.85",
            "pass_rate": "0.9",
            "error_patterns": [],
            "quality_trends": [],
            "improvement_areas": [],
            "created_at": "2026-01-15T12:00:00Z",
            "created_by": "anonymous",
        }

        with patch(
            "src.self_improvement.analysis.pattern_detector.generate_analysis_report",
            new_callable=AsyncMock,
            return_value=mock_report,
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/self-improvement/analysis/reports",
                    json={"prompt_name": "research_system", "window_hours": 24},
                )

        assert response.status_code == 200
        data = response.json()
        assert data["report_id"] == "r-001"
        assert data["evaluation_count"] == 10

    @pytest.mark.asyncio
    async def test_get_report_not_found(self) -> None:
        """Should return 404 for nonexistent report."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/self-improvement/analysis/reports/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_reports(self) -> None:
        """Should list analysis reports."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/self-improvement/analysis/reports")

        assert response.status_code == 200
        data = response.json()
        assert "reports" in data
        assert "count" in data


class TestProposalEndpoints:
    """Tests for /api/v1/self-improvement/proposals endpoints."""

    @pytest.mark.asyncio
    async def test_create_proposal_missing_fields(self) -> None:
        """Should return 422 for missing required fields."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/self-improvement/proposals",
                json={},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_get_proposal_not_found(self) -> None:
        """Should return 404 for nonexistent proposal."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/self-improvement/proposals/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_review_proposal_validation(self) -> None:
        """Should return 422 for invalid decision."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/self-improvement/proposals/prop-1/review",
                json={"decision": "invalid_decision"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_list_proposals(self) -> None:
        """Should list proposals."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/self-improvement/proposals")

        assert response.status_code == 200
        data = response.json()
        assert "proposals" in data
        assert "count" in data

    @pytest.mark.asyncio
    async def test_review_proposal_not_found(self) -> None:
        """Should return 404 for reviewing nonexistent proposal."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/self-improvement/proposals/nonexistent/review",
                json={"decision": "approved"},
            )

        assert response.status_code == 404
