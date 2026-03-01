"""Application configuration via Pydantic Settings.

Reads from environment variables and .env file. Fails fast on missing
required values at startup.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Environment ──────────────────────────────────
    app_env: Literal["local", "staging", "production"] = "local"
    app_debug: bool = False
    app_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # ── AWS ──────────────────────────────────────────
    aws_region: str = "us-east-1"
    aws_endpoint_url: str | None = None

    # ── Bedrock ──────────────────────────────────────
    bedrock_embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    bedrock_max_tokens: int = 4096
    bedrock_temperature: float = Field(default=0.3, ge=0.0, le=1.0)
    bedrock_endpoint_url: str | None = None

    # ── Google Vertex AI ───────────────────────────────
    google_credentials_file: str = "google-key.json"
    google_project: str = ""
    google_location: str = "us-central1"
    google_max_tokens: int = 4096
    google_temperature: float = Field(default=0.3, ge=0.0, le=1.0)
    google_thinking_budget: int = -1
    google_request_timeout: int = 120

    # ── DynamoDB ─────────────────────────────────────
    dynamodb_sessions_table: str = "agent_sessions"
    dynamodb_checkpoints_table: str = "langgraph_checkpoints"
    dynamodb_checkpoint_writes_table: str = "langgraph_checkpoint_writes"
    dynamodb_memory_store_table: str = "memory_store"

    # ── OpenSearch ───────────────────────────────────
    opensearch_endpoint: str = "http://localhost:9200"
    opensearch_index: str = "knowledge_base"
    opensearch_username: str = "admin"
    opensearch_password: str = ""

    # ── Redis ────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    redis_facts_prefix: str = "facts:"
    redis_stream_name: str = "fact_audit"
    redis_cache_ttl: int = 3600

    # ── LangSmith ───────────────────────────────────
    langsmith_api_key: str = ""
    langsmith_project: str = "research-analyst-agent"
    langsmith_tracing: bool = True

    # ── DeepEval ─────────────────────────────────────
    deepeval_api_key: str = ""

    # ── OpenTelemetry ────────────────────────────────
    otel_enabled: bool = True
    otel_service_name: str = "research-analyst-agent"
    otel_exporter_endpoint: str = "http://localhost:4317"
    otel_traces_enabled: bool = True
    otel_metrics_enabled: bool = True
    otel_metric_export_interval_ms: int = 60_000
    otel_trace_sample_rate: float = Field(default=1.0, ge=0.0, le=1.0)

    # ── API Security ─────────────────────────────────
    api_key: str = ""
    api_rate_limit_research: int = 10
    api_rate_limit_models: int = 30
    allowed_model_ids_raw: str = ""

    @property
    def allowed_model_ids(self) -> list[str]:
        """Parse pipe-separated model ID allowlist."""
        if not self.allowed_model_ids_raw:
            return []
        return [m.strip() for m in self.allowed_model_ids_raw.split("|") if m.strip()]

    # ── API Server ───────────────────────────────────
    api_host: str = "0.0.0.0"  # noqa: S104
    api_port: int = 8000
    api_workers: int = 1

    @model_validator(mode="after")
    def _validate_production(self) -> Settings:
        """Ensure production has required secrets and no insecure defaults."""
        if self.app_env == "production":
            if not self.langsmith_api_key:
                raise ValueError("LANGSMITH_API_KEY is required in production")
            if not self.api_key:
                raise ValueError("API_KEY is required in production")
            if self.opensearch_password == "Admin123!":  # noqa: S105
                raise ValueError("OPENSEARCH_PASSWORD must be changed from the default in production")
        return self

    @property
    def is_local(self) -> bool:
        """Check if running in local development mode."""
        return self.app_env == "local"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
