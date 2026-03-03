"""Exception hierarchy for the Monolic Multi-Agents system.

Base: AgentBaseError
Subclasses: AuthenticationError, ResearchError, MemoryError, MCPError,
            LLMProviderError, BedrockError, ValidationError

All exceptions carry structured context for JSON API responses.
"""

from __future__ import annotations

from typing import Any


class AgentBaseError(Exception):
    """Base exception for all agent errors.

    Args:
        message: Human-readable error description.
        code: Machine-readable error code (e.g., "BEDROCK_TIMEOUT").
        detail: Optional structured context for debugging.
    """

    def __init__(
        self,
        message: str,
        code: str = "AGENT_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.detail = detail or {}

    def to_dict(self) -> dict[str, Any]:
        """Serialize for JSON API responses."""
        return {
            "error": self.message,
            "code": self.code,
            "detail": self.detail,
        }


class AuthenticationError(AgentBaseError):
    """Authentication or authorization error."""

    def __init__(
        self,
        message: str,
        code: str = "AUTH_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class ResearchError(AgentBaseError):
    """Error during research phase (search, retrieval, analysis)."""

    def __init__(
        self,
        message: str,
        code: str = "RESEARCH_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class MemoryError(AgentBaseError):
    """Error in memory operations (DynamoDB, Redis, OpenSearch)."""

    def __init__(
        self,
        message: str,
        code: str = "MEMORY_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class MCPError(AgentBaseError):
    """Error in MCP integrations (Email, Slack).

    MCP errors should fail open — log but do not block agent output.
    """

    def __init__(
        self,
        message: str,
        code: str = "MCP_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class LLMProviderError(AgentBaseError):
    """Error communicating with an LLM provider (Bedrock, Vertex AI, etc.)."""

    def __init__(
        self,
        message: str,
        code: str = "LLM_PROVIDER_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class BedrockError(LLMProviderError):
    """Error communicating with AWS Bedrock."""

    def __init__(
        self,
        message: str,
        code: str = "BEDROCK_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class ValidationError(AgentBaseError):
    """Input validation error."""

    def __init__(
        self,
        message: str,
        code: str = "VALIDATION_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)


class SelfImprovementError(AgentBaseError):
    """Error in the self-improvement pipeline (evaluation, analysis, proposals)."""

    def __init__(
        self,
        message: str,
        code: str = "SELF_IMPROVEMENT_ERROR",
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code, detail)
