"""LangSmith tracing configuration.

LangSmith auto-traces LangGraph runs. Tags: user_id, session_id, topic, env.
"""

from __future__ import annotations

import os

import structlog

from src.config import get_settings

logger = structlog.get_logger(__name__)


def configure_tracing() -> None:
    """Configure LangSmith tracing from application settings.

    Sets the required environment variables for LangSmith SDK
    to auto-instrument LangGraph agent runs.
    """
    settings = get_settings()

    if not settings.langsmith_api_key:
        logger.info("langsmith_tracing_disabled", reason="no API key")
        return

    os.environ["LANGCHAIN_TRACING_V2"] = "true" if settings.langsmith_tracing else "false"
    os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project

    logger.info(
        "langsmith_tracing_configured",
        project=settings.langsmith_project,
        tracing_enabled=settings.langsmith_tracing,
    )
