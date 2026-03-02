"""Unit tests for the prompt proposal generator."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestParseResponse:
    """Tests for _parse_llm_response()."""

    def test_valid_json(self) -> None:
        """Should parse valid JSON response."""
        from src.self_improvement.prompts.proposal_generator import _parse_llm_response

        content = json.dumps(
            {
                "proposed_prompt": "Improved prompt text",
                "change_description": "Added clarity",
                "expected_improvement": "Better relevancy",
            }
        )
        result = _parse_llm_response(content)
        assert result["proposed_prompt"] == "Improved prompt text"

    def test_json_with_markdown_fences(self) -> None:
        """Should strip markdown fences and parse JSON."""
        from src.self_improvement.prompts.proposal_generator import _parse_llm_response

        content = '```json\n{"proposed_prompt": "test", "change_description": "d", "expected_improvement": "e"}\n```'
        result = _parse_llm_response(content)
        assert result["proposed_prompt"] == "test"

    def test_invalid_json_preserves_raw(self) -> None:
        """Should preserve raw text when JSON parsing fails."""
        from src.self_improvement.prompts.proposal_generator import _parse_llm_response

        content = "This is not JSON"
        result = _parse_llm_response(content)
        assert result["proposed_prompt"] == "This is not JSON"
        assert "not valid JSON" in result["change_description"]


class TestGetCurrentPrompt:
    """Tests for _get_current_prompt()."""

    def test_valid_prompt_name(self) -> None:
        """Should resolve a known prompt name to text."""
        from src.self_improvement.prompts.proposal_generator import _get_current_prompt

        text = _get_current_prompt("research_system")
        assert isinstance(text, str)
        assert len(text) > 0

    def test_invalid_prompt_name(self) -> None:
        """Should raise ValueError for unknown prompt name."""
        from src.self_improvement.prompts.proposal_generator import _get_current_prompt

        with pytest.raises(ValueError, match="Unknown prompt name"):
            _get_current_prompt("nonexistent_prompt")


class TestGenerateProposal:
    """Tests for generate_proposal()."""

    @pytest.mark.asyncio
    async def test_generates_proposal(self, mock_dynamodb: Any) -> None:
        """Should generate and persist a proposal from a report."""
        # Seed a report
        from src.self_improvement.analysis.repository import put_analysis_report

        put_analysis_report(
            {
                "report_id": "report-for-proposal",
                "report_type": "on_demand",
                "prompt_name": "research_system",
                "avg_relevancy": "0.6",
                "avg_faithfulness": "0.7",
                "avg_hallucination": "0.4",
                "pass_rate": "0.5",
                "error_patterns": [],
                "quality_trends": [],
                "improvement_areas": [],
                "created_at": "2026-01-15T12:00:00Z",
            }
        )

        mock_response = MagicMock()
        mock_response.content = json.dumps(
            {
                "proposed_prompt": "Improved research prompt",
                "change_description": "Added better instructions",
                "expected_improvement": "Better relevancy scores",
            }
        )
        mock_response.usage_metadata = {"output_tokens": 150}

        with patch(
            "src.self_improvement.prompts.proposal_generator.invoke_llm_with_fallback",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            from src.self_improvement.prompts.proposal_generator import generate_proposal

            proposal = await generate_proposal(
                report_id="report-for-proposal",
                prompt_name="research_system",
            )

        assert proposal["proposal_id"]
        assert proposal["proposed_prompt"] == "Improved research prompt"
        assert proposal["safety_status"] == "pending"
        assert proposal["review_status"] == "pending"
        assert proposal["generation_tokens"] == 150

    @pytest.mark.asyncio
    async def test_report_not_found(self, mock_dynamodb: Any) -> None:
        """Should raise ValueError when report doesn't exist."""
        from src.self_improvement.prompts.proposal_generator import generate_proposal

        with pytest.raises(ValueError, match="not found"):
            await generate_proposal(
                report_id="nonexistent",
                prompt_name="research_system",
            )


class TestProposalRepository:
    """Tests for DynamoDB proposal repository."""

    def test_put_and_get(self, mock_dynamodb: Any) -> None:
        """Should persist and retrieve proposal."""
        from src.self_improvement.prompts.repository import get_proposal, put_proposal

        proposal = {
            "proposal_id": "prop-001",
            "prompt_name": "research_system",
            "report_id": "report-001",
            "proposed_prompt": "New prompt",
            "review_status": "pending",
            "created_at": "2026-01-15T12:00:00Z",
        }

        put_proposal(proposal)
        result = get_proposal("prop-001")

        assert result is not None
        assert result["proposed_prompt"] == "New prompt"

    def test_update_proposal(self, mock_dynamodb: Any) -> None:
        """Should update specific fields on a proposal."""
        from src.self_improvement.prompts.repository import (
            get_proposal,
            put_proposal,
            update_proposal,
        )

        put_proposal(
            {
                "proposal_id": "prop-002",
                "prompt_name": "research_system",
                "review_status": "pending",
                "created_at": "2026-01-15T12:00:00Z",
            }
        )

        update_proposal(
            "prop-002",
            {
                "review_status": "approved",
                "reviewed_by": "admin",
            },
        )

        result = get_proposal("prop-002")
        assert result is not None
        assert result["review_status"] == "approved"
        assert result["reviewed_by"] == "admin"

    def test_list_by_review_status(self, mock_dynamodb: Any) -> None:
        """Should filter proposals by review status."""
        from src.self_improvement.prompts.repository import list_proposals, put_proposal

        put_proposal(
            {
                "proposal_id": "p1",
                "prompt_name": "a",
                "review_status": "pending",
                "created_at": "2026-01-15T12:00:00Z",
            }
        )
        put_proposal(
            {
                "proposal_id": "p2",
                "prompt_name": "b",
                "review_status": "approved",
                "created_at": "2026-01-15T13:00:00Z",
            }
        )

        result = list_proposals(review_status="pending")
        assert len(result) == 1
        assert result[0]["proposal_id"] == "p1"
