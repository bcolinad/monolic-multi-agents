"""Unit tests for the safety validator."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest


class TestCheckBedrockGuardrail:
    """Tests for _check_bedrock_guardrail()."""

    def test_passed(self) -> None:
        """Should return passed when guardrail action is NONE."""
        mock_client = MagicMock()
        mock_client.apply_guardrail.return_value = {
            "action": "NONE",
            "outputs": [],
            "assessments": [],
        }

        with (
            patch("boto3.client", return_value=mock_client),
            patch(
                "src.self_improvement.prompts.safety_validator.get_settings",
                return_value=MagicMock(
                    bedrock_guardrail_id="test-guardrail",
                    bedrock_guardrail_version="DRAFT",
                    aws_region="us-east-1",
                    bedrock_endpoint_url=None,
                ),
            ),
        ):
            from src.self_improvement.prompts.safety_validator import _check_bedrock_guardrail

            result = _check_bedrock_guardrail("Safe prompt text")

        assert result["status"] == "passed"

    def test_failed(self) -> None:
        """Should return failed when guardrail blocks content."""
        mock_client = MagicMock()
        mock_client.apply_guardrail.return_value = {
            "action": "GUARDRAIL_INTERVENED",
            "outputs": [{"text": "Blocked"}],
            "assessments": [{"topicPolicy": {"topics": [{"name": "illegal"}]}}],
        }

        with (
            patch("boto3.client", return_value=mock_client),
            patch(
                "src.self_improvement.prompts.safety_validator.get_settings",
                return_value=MagicMock(
                    bedrock_guardrail_id="test-guardrail",
                    bedrock_guardrail_version="DRAFT",
                    aws_region="us-east-1",
                    bedrock_endpoint_url=None,
                ),
            ),
        ):
            from src.self_improvement.prompts.safety_validator import _check_bedrock_guardrail

            result = _check_bedrock_guardrail("Unsafe prompt")

        assert result["status"] == "failed"

    def test_skipped_no_guardrail(self) -> None:
        """Should skip when no guardrail is configured."""
        with patch(
            "src.self_improvement.prompts.safety_validator.get_settings",
            return_value=MagicMock(bedrock_guardrail_id=""),
        ):
            from src.self_improvement.prompts.safety_validator import _check_bedrock_guardrail

            result = _check_bedrock_guardrail("Any text")

        assert result["status"] == "skipped"


class TestCheckVertexAISafety:
    """Tests for _check_vertexai_safety()."""

    def test_passed(self) -> None:
        """Should return passed when LLM call succeeds."""
        mock_llm_class = MagicMock()
        mock_llm_instance = MagicMock()
        mock_llm_instance.invoke.return_value = MagicMock(content="OK")
        mock_llm_class.return_value = mock_llm_instance

        with (
            patch(
                "src.self_improvement.prompts.safety_validator.get_settings",
                return_value=MagicMock(
                    vertexai_safety_hate_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    vertexai_safety_dangerous_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    vertexai_safety_sexual_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    vertexai_safety_harassment_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    google_project="test-project",
                    google_location="us-central1",
                ),
            ),
            patch(
                "langchain_google_genai.ChatGoogleGenerativeAI",
                mock_llm_class,
            ),
        ):
            from src.self_improvement.prompts.safety_validator import _check_vertexai_safety

            result = _check_vertexai_safety("Safe prompt")

        assert result["status"] == "passed"

    def test_failed_safety_block(self) -> None:
        """Should return failed when safety filter blocks."""
        mock_llm_class = MagicMock()
        mock_llm_instance = MagicMock()
        mock_llm_instance.invoke.side_effect = Exception("Response blocked by safety filters")
        mock_llm_class.return_value = mock_llm_instance

        with (
            patch(
                "src.self_improvement.prompts.safety_validator.get_settings",
                return_value=MagicMock(
                    vertexai_safety_hate_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    vertexai_safety_dangerous_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    vertexai_safety_sexual_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    vertexai_safety_harassment_threshold="BLOCK_MEDIUM_AND_ABOVE",
                    google_project="test-project",
                    google_location="us-central1",
                ),
            ),
            patch(
                "langchain_google_genai.ChatGoogleGenerativeAI",
                mock_llm_class,
            ),
        ):
            from src.self_improvement.prompts.safety_validator import _check_vertexai_safety

            result = _check_vertexai_safety("Unsafe prompt")

        assert result["status"] == "failed"


class TestValidateProposalSafety:
    """Tests for validate_proposal_safety()."""

    @pytest.mark.asyncio
    async def test_both_pass(self, mock_dynamodb: Any) -> None:
        """Should set safety_status to passed when both checks pass."""
        from src.self_improvement.prompts.repository import put_proposal

        put_proposal(
            {
                "proposal_id": "prop-safety-1",
                "prompt_name": "research_system",
                "proposed_prompt": "Safe improved prompt",
                "review_status": "pending",
                "safety_status": "pending",
                "created_at": "2026-01-15T12:00:00Z",
            }
        )

        with (
            patch(
                "src.self_improvement.prompts.safety_validator._check_bedrock_guardrail",
                return_value={"status": "passed"},
            ),
            patch(
                "src.self_improvement.prompts.safety_validator._check_vertexai_safety",
                return_value={"status": "passed"},
            ),
        ):
            from src.self_improvement.prompts.safety_validator import validate_proposal_safety

            result = await validate_proposal_safety("prop-safety-1")

        assert result["safety_status"] == "passed"

    @pytest.mark.asyncio
    async def test_bedrock_fails(self, mock_dynamodb: Any) -> None:
        """Should set safety_status to failed when Bedrock guardrail fails."""
        from src.self_improvement.prompts.repository import put_proposal

        put_proposal(
            {
                "proposal_id": "prop-safety-2",
                "prompt_name": "research_system",
                "proposed_prompt": "Blocked prompt",
                "review_status": "pending",
                "safety_status": "pending",
                "created_at": "2026-01-15T12:00:00Z",
            }
        )

        with (
            patch(
                "src.self_improvement.prompts.safety_validator._check_bedrock_guardrail",
                return_value={"status": "failed", "reason": "Content policy violation"},
            ),
            patch(
                "src.self_improvement.prompts.safety_validator._check_vertexai_safety",
                return_value={"status": "passed"},
            ),
        ):
            from src.self_improvement.prompts.safety_validator import validate_proposal_safety

            result = await validate_proposal_safety("prop-safety-2")

        assert result["safety_status"] == "failed"

    @pytest.mark.asyncio
    async def test_proposal_not_found(self, mock_dynamodb: Any) -> None:
        """Should raise ValueError for nonexistent proposal."""
        from src.self_improvement.prompts.safety_validator import validate_proposal_safety

        with pytest.raises(ValueError, match="not found"):
            await validate_proposal_safety("nonexistent")

    @pytest.mark.asyncio
    async def test_skipped_counts_as_pass(self, mock_dynamodb: Any) -> None:
        """Should set passed when both checks are skipped."""
        from src.self_improvement.prompts.repository import put_proposal

        put_proposal(
            {
                "proposal_id": "prop-safety-3",
                "prompt_name": "research_system",
                "proposed_prompt": "Prompt text",
                "review_status": "pending",
                "safety_status": "pending",
                "created_at": "2026-01-15T12:00:00Z",
            }
        )

        with (
            patch(
                "src.self_improvement.prompts.safety_validator._check_bedrock_guardrail",
                return_value={"status": "skipped"},
            ),
            patch(
                "src.self_improvement.prompts.safety_validator._check_vertexai_safety",
                return_value={"status": "skipped"},
            ),
        ):
            from src.self_improvement.prompts.safety_validator import validate_proposal_safety

            result = await validate_proposal_safety("prop-safety-3")

        assert result["safety_status"] == "passed"
