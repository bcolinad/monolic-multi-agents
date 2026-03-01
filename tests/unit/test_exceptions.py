"""Unit tests for exception hierarchy."""

from __future__ import annotations

from src.core.exceptions import (
    AgentBaseError,
    BedrockError,
    LLMProviderError,
    MCPError,
    MemoryError,
    ResearchError,
    ValidationError,
)


class TestExceptionHierarchy:
    """Tests for the exception class hierarchy."""

    def test_agent_base_error(self) -> None:
        """AgentBaseError should carry message, code, and detail."""
        exc = AgentBaseError("test error", code="TEST_CODE", detail={"key": "value"})
        assert str(exc) == "test error"
        assert exc.message == "test error"
        assert exc.code == "TEST_CODE"
        assert exc.detail == {"key": "value"}

    def test_agent_base_error_to_dict(self) -> None:
        """to_dict should produce structured JSON response."""
        exc = AgentBaseError("test", code="CODE", detail={"x": 1})
        result = exc.to_dict()
        assert result == {"error": "test", "code": "CODE", "detail": {"x": 1}}

    def test_agent_base_error_defaults(self) -> None:
        """Default code and detail should be set."""
        exc = AgentBaseError("msg")
        assert exc.code == "AGENT_ERROR"
        assert exc.detail == {}

    def test_research_error_is_agent_error(self) -> None:
        """ResearchError should be a subclass of AgentBaseError."""
        exc = ResearchError("search failed")
        assert isinstance(exc, AgentBaseError)
        assert exc.code == "RESEARCH_ERROR"

    def test_memory_error_is_agent_error(self) -> None:
        """MemoryError should be a subclass of AgentBaseError."""
        exc = MemoryError("redis down")
        assert isinstance(exc, AgentBaseError)
        assert exc.code == "MEMORY_ERROR"

    def test_mcp_error_is_agent_error(self) -> None:
        """MCPError should be a subclass of AgentBaseError."""
        exc = MCPError("slack failed")
        assert isinstance(exc, AgentBaseError)
        assert exc.code == "MCP_ERROR"

    def test_llm_provider_error_is_agent_error(self) -> None:
        """LLMProviderError should be a subclass of AgentBaseError."""
        exc = LLMProviderError("provider failed")
        assert isinstance(exc, AgentBaseError)
        assert exc.code == "LLM_PROVIDER_ERROR"

    def test_bedrock_error_is_llm_provider_error(self) -> None:
        """BedrockError should be a subclass of LLMProviderError."""
        exc = BedrockError("timeout")
        assert isinstance(exc, LLMProviderError)
        assert isinstance(exc, AgentBaseError)
        assert exc.code == "BEDROCK_ERROR"

    def test_validation_error_is_agent_error(self) -> None:
        """ValidationError should be a subclass of AgentBaseError."""
        exc = ValidationError("invalid input")
        assert isinstance(exc, AgentBaseError)
        assert exc.code == "VALIDATION_ERROR"

    def test_all_errors_serializable(self) -> None:
        """All error subclasses should produce valid to_dict output."""
        errors = [
            ResearchError("a"),
            MemoryError("b"),
            MCPError("c"),
            LLMProviderError("d"),
            BedrockError("e"),
            ValidationError("f"),
        ]
        for exc in errors:
            d = exc.to_dict()
            assert "error" in d
            assert "code" in d
            assert "detail" in d
