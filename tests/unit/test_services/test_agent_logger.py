"""Unit tests for agent_logger service."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from src.services.agent_logger import log_agent_execution


class TestLogAgentExecution:
    """Tests for the high-level log_agent_execution function."""

    @pytest.mark.asyncio
    async def test_returns_log_entry(self) -> None:
        with patch("src.services.agent_logger.save_agent_log") as mock_save:
            result = await log_agent_execution(
                session_id="sess-1",
                agent_name="brain",
                user_id="user-1",
                input_summary="test query",
                output_summary="test result",
                duration_ms=1500,
                estimated_cost=0.05,
                input_tokens=100,
                output_tokens=50,
                status="success",
            )

            mock_save.assert_called_once()
            assert result["session_id"] == "sess-1"
            assert result["agent_name"] == "brain"
            assert result["duration_ms"] == 1500
            assert "log_id" in result
            assert "created_at" in result

    @pytest.mark.asyncio
    async def test_truncates_long_summaries(self) -> None:
        long_text = "x" * 1000
        with patch("src.services.agent_logger.save_agent_log") as mock_save:
            result = await log_agent_execution(
                session_id="sess-1",
                agent_name="brain",
                user_id="user-1",
                input_summary=long_text,
                output_summary=long_text,
                duration_ms=100,
            )

            assert len(result["input_summary"]) == 500
            assert len(result["output_summary"]) == 500
            mock_save.assert_called_once()

    @pytest.mark.asyncio
    async def test_includes_error_detail(self) -> None:
        with patch("src.services.agent_logger.save_agent_log"):
            result = await log_agent_execution(
                session_id="sess-1",
                agent_name="brain",
                user_id="user-1",
                input_summary="query",
                output_summary="",
                duration_ms=100,
                status="failed",
                error_detail="LLM timeout",
            )

            assert result["status"] == "failed"
            assert result["error_detail"] == "LLM timeout"

    @pytest.mark.asyncio
    async def test_handles_save_failure_gracefully(self) -> None:
        with patch("src.services.agent_logger.save_agent_log", side_effect=Exception("DynamoDB error")):
            result = await log_agent_execution(
                session_id="sess-1",
                agent_name="brain",
                user_id="user-1",
                input_summary="query",
                output_summary="result",
                duration_ms=100,
            )

            # Should still return the entry, not raise
            assert result["agent_name"] == "brain"

    @pytest.mark.asyncio
    async def test_optional_langsmith_trace_id(self) -> None:
        with patch("src.services.agent_logger.save_agent_log"):
            result = await log_agent_execution(
                session_id="sess-1",
                agent_name="brain",
                user_id="user-1",
                input_summary="query",
                output_summary="result",
                duration_ms=100,
                langsmith_trace_id="trace-123",
            )

            assert result["langsmith_trace_id"] == "trace-123"
