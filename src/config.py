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

    # ── LLM Concurrency ─────────────────────────────────
    llm_max_concurrency: int = 5  # Max concurrent LLM API calls (prevents throttling)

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

    # ── Agent Execution Logs ──────────────────────────
    dynamodb_agent_execution_logs_table: str = "agent_execution_logs"
    voice_model_id: str = "us.anthropic.claude-haiku-4-5-20251001-v1:0"

    # ── MCP — Slack ────────────────────────────────────
    slack_mcp_enabled: bool = False
    slack_bot_token: str = ""
    slack_default_channel: str = ""

    # ── MCP — Email ────────────────────────────────────
    email_mcp_enabled: bool = False
    email_smtp_host: str = ""
    email_smtp_port: int = 587
    email_smtp_user: str = ""
    email_smtp_password: str = ""
    email_from_address: str = ""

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
    redis_jwt_blacklist_prefix: str = "jwt_blacklist:"
    redis_session_prefix: str = "session:"

    # ── LangSmith ───────────────────────────────────
    langsmith_api_key: str = ""
    langsmith_project: str = "monolic-multi-agents"
    langsmith_tracing: bool = True

    # ── DeepEval ─────────────────────────────────────
    deepeval_api_key: str = ""

    # ── OpenTelemetry ────────────────────────────────
    otel_enabled: bool = True
    otel_service_name: str = "monolic-multi-agents"
    otel_exporter_endpoint: str = "http://localhost:4317"
    otel_traces_enabled: bool = True
    otel_metrics_enabled: bool = True
    otel_metric_export_interval_ms: int = 60_000
    otel_trace_sample_rate: float = Field(default=1.0, ge=0.0, le=1.0)

    # ── JWT Authentication ──────────────────────────────
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 10080  # 1 week
    jwt_refresh_token_expire_minutes: int = 20160  # 2 weeks
    admin_email: str = ""
    admin_password: str = ""
    dynamodb_users_table: str = "users"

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

    # ── Cost Monitoring ────────────────────────────────
    dynamodb_conversation_costs_table: str = "conversation_costs"
    dynamodb_usage_summary_table: str = "usage_summary"
    cost_pricing_config_raw: str = ""

    @property
    def cost_pricing(self) -> dict[str, dict[str, float]]:
        """Parse pipe-separated pricing config.

        Format: ``model_id:input_per_1k:output_per_1k|...``
        """
        if not self.cost_pricing_config_raw:
            return {}
        result: dict[str, dict[str, float]] = {}
        for entry in self.cost_pricing_config_raw.split("|"):
            parts = entry.strip().split(":")
            if len(parts) >= 3:
                model = ":".join(parts[:-2])
                result[model] = {
                    "input_per_1k": float(parts[-2]),
                    "output_per_1k": float(parts[-1]),
                }
        return result

    # ── Bedrock Guardrails ─────────────────────────────
    bedrock_guardrail_id: str = ""
    bedrock_guardrail_version: str = "DRAFT"

    # ── Vertex AI Safety Filters ───────────────────────
    vertexai_safety_hate_threshold: str = "BLOCK_MEDIUM_AND_ABOVE"
    vertexai_safety_dangerous_threshold: str = "BLOCK_MEDIUM_AND_ABOVE"
    vertexai_safety_sexual_threshold: str = "BLOCK_MEDIUM_AND_ABOVE"
    vertexai_safety_harassment_threshold: str = "BLOCK_MEDIUM_AND_ABOVE"

    # ── Prompt Management ──────────────────────────────
    bedrock_prompt_management_enabled: bool = True
    vertexai_prompt_management_enabled: bool = True
    bedrock_prompt_ids_raw: str = ""
    vertexai_prompt_ids_raw: str = ""

    @property
    def bedrock_prompt_ids(self) -> dict[str, str]:
        """Parse pipe-separated prompt name→ID mapping.

        Format: ``name:id|name:id|...``
        """
        return self._parse_prompt_ids(self.bedrock_prompt_ids_raw)

    @property
    def vertexai_prompt_ids(self) -> dict[str, str]:
        """Parse pipe-separated prompt name→ID mapping.

        Format: ``name:id|name:id|...``
        """
        return self._parse_prompt_ids(self.vertexai_prompt_ids_raw)

    @staticmethod
    def _parse_prompt_ids(raw: str) -> dict[str, str]:
        """Parse pipe-separated ``name:id`` pairs into a dict."""
        if not raw:
            return {}
        result: dict[str, str] = {}
        for entry in raw.split("|"):
            parts = entry.strip().split(":", 1)
            if len(parts) == 2:
                result[parts[0].strip()] = parts[1].strip()
        return result

    # ── Self-Improvement ──────────────────────────────
    self_improvement_enabled: bool = False
    self_improvement_eval_sample_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    dynamodb_evaluation_records_table: str = "evaluation_records"
    dynamodb_analysis_reports_table: str = "analysis_reports"
    dynamodb_prompt_proposals_table: str = "prompt_proposals"
    eval_relevancy_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    eval_faithfulness_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    eval_hallucination_threshold: float = Field(default=0.3, ge=0.0, le=1.0)
    analysis_min_evaluations: int = 10
    analysis_window_hours: int = 24
    prompt_improvement_model_id: str = ""
    api_rate_limit_self_improvement: int = 20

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
            if not self.api_key and not self.jwt_secret_key:
                raise ValueError("API_KEY or JWT_SECRET_KEY is required in production")
            if self.jwt_secret_key and len(self.jwt_secret_key) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters in production")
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
