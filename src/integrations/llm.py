"""Provider-agnostic LLM factory.

Supports AWS Bedrock and Google Vertex AI via LangChain's BaseChatModel
interface. Vertex AI dependency (langchain-google-genai) is lazy-imported so
Bedrock-only deployments don't need the Google Cloud SDK.

The ``list_available_models`` function makes **real API calls** to each cloud
provider, so valid credentials are required.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, cast

import structlog
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import Runnable
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from src.config import get_settings
from src.core.exceptions import LLMProviderError

logger = structlog.get_logger(__name__)

LLMClientType = Literal["bedrock", "vertexai"]

# ── Private helpers ──────────────────────────────────────────────────────


def _create_bedrock_llm(model_id: str | None = None) -> BaseChatModel:
    """Create a ChatBedrock instance.

    Args:
        model_id: The Bedrock model ID (e.g. ``anthropic.claude-sonnet-4-20250514-v1:0``).

    Returns:
        Configured ChatBedrock instance.

    Raises:
        LLMProviderError: If model_id is not provided.
    """
    if not model_id:
        raise LLMProviderError(
            message="model_id is required for Bedrock. Pass llm_client_model_id in the request body.",
            code="MISSING_MODEL_ID",
            detail={"provider": "bedrock"},
        )

    from langchain_aws import ChatBedrock

    settings = get_settings()

    kwargs: dict[str, Any] = {
        "model_id": model_id,
        "region_name": settings.aws_region,
        "model_kwargs": {
            "max_tokens": settings.bedrock_max_tokens,
            "temperature": settings.bedrock_temperature,
        },
    }

    if settings.bedrock_endpoint_url:
        kwargs["endpoint_url"] = settings.bedrock_endpoint_url

    # Apply Bedrock Guardrails if configured
    if settings.bedrock_guardrail_id:
        kwargs["guardrails"] = {
            "guardrailIdentifier": settings.bedrock_guardrail_id,
            "guardrailVersion": settings.bedrock_guardrail_version,
            "trace": "enabled",
        }

    logger.info(
        "llm_created",
        provider="bedrock",
        model_id=model_id,
        region=settings.aws_region,
        guardrail_id=settings.bedrock_guardrail_id or None,
    )

    return ChatBedrock(**kwargs)


def _configure_google_credentials(credentials_file: str) -> None:
    """Set GOOGLE_APPLICATION_CREDENTIALS if not already set.

    Args:
        credentials_file: Path to the service-account JSON key file.

    Raises:
        LLMProviderError: If the credentials file does not exist.
    """
    if os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        return

    path = Path(credentials_file)
    if not path.is_absolute():
        path = Path.cwd() / path

    if not path.exists():
        raise LLMProviderError(
            message=f"Google credentials file not found: {path}",
            code="VERTEXAI_CREDENTIALS_MISSING",
            detail={"path": str(path)},
        )

    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(path)
    logger.info("google_credentials_configured", path=str(path))


def _create_vertexai_llm(model_id: str | None = None) -> BaseChatModel:
    """Create a ChatGoogleGenerativeAI instance routed through Vertex AI.

    Uses the service-account key at ``google_credentials_file`` for auth.

    Args:
        model_id: The Vertex AI model ID (e.g. ``gemini-2.0-flash``).

    Returns:
        Configured ChatGoogleGenerativeAI instance.

    Raises:
        LLMProviderError: If model_id is missing, langchain-google-genai
            is not installed, or credentials are missing.
    """
    if not model_id:
        raise LLMProviderError(
            message="model_id is required for Vertex AI. Pass llm_client_model_id in the request body.",
            code="MISSING_MODEL_ID",
            detail={"provider": "vertexai"},
        )

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError as exc:
        raise LLMProviderError(
            message="langchain-google-genai is not installed. Install with: uv sync --extra vertexai",
            code="VERTEXAI_MISSING_DEPENDENCY",
        ) from exc

    settings = get_settings()

    _configure_google_credentials(settings.google_credentials_file)

    kwargs: dict[str, Any] = {
        "model": model_id,
        "vertexai": True,
        "temperature": settings.google_temperature,
        "max_output_tokens": settings.google_max_tokens,
        "timeout": settings.google_request_timeout,
    }

    if settings.google_project:
        kwargs["project"] = settings.google_project
    if settings.google_location:
        kwargs["location"] = settings.google_location
    if settings.google_thinking_budget >= 0:
        kwargs["thinking_budget"] = settings.google_thinking_budget

    # Apply Vertex AI Safety Filters
    try:
        from langchain_google_genai import HarmBlockThreshold, HarmCategory

        _threshold_map: dict[str, Any] = {
            "BLOCK_NONE": HarmBlockThreshold.BLOCK_NONE,
            "BLOCK_LOW_AND_ABOVE": HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            "BLOCK_MEDIUM_AND_ABOVE": HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            "BLOCK_ONLY_HIGH": HarmBlockThreshold.BLOCK_ONLY_HIGH,
        }
        safety_settings = {
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: _threshold_map.get(
                settings.vertexai_safety_hate_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
            ),
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: _threshold_map.get(
                settings.vertexai_safety_dangerous_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
            ),
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: _threshold_map.get(
                settings.vertexai_safety_sexual_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
            ),
            HarmCategory.HARM_CATEGORY_HARASSMENT: _threshold_map.get(
                settings.vertexai_safety_harassment_threshold, HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
            ),
        }
        kwargs["safety_settings"] = safety_settings
    except ImportError:
        pass  # Safety filters are optional — skip if langchain-google-genai not installed

    logger.info(
        "llm_created",
        provider="vertexai",
        model_id=model_id,
        project=settings.google_project,
        location=settings.google_location,
    )

    return cast("BaseChatModel", ChatGoogleGenerativeAI(**kwargs))


_LLM_FACTORIES: dict[str, Callable[[str | None], BaseChatModel]] = {
    "bedrock": _create_bedrock_llm,
    "vertexai": _create_vertexai_llm,
}

# ── Real-API model listing helpers ───────────────────────────────────────


def _list_bedrock_models() -> list[str]:
    """Query AWS Bedrock for available Anthropic foundation models.

    Returns:
        List of active Anthropic model IDs in the configured region.

    Raises:
        LLMProviderError: If the API call fails.
    """
    import boto3
    from botocore.exceptions import ClientError, NoCredentialsError

    settings = get_settings()

    kwargs: dict[str, str] = {"region_name": settings.aws_region}
    if settings.bedrock_endpoint_url:
        kwargs["endpoint_url"] = settings.bedrock_endpoint_url

    try:
        client = boto3.client("bedrock", **kwargs)  # type: ignore[call-overload]
        response = client.list_foundation_models(byProvider="Anthropic")
    except NoCredentialsError as exc:
        raise LLMProviderError(
            message="No AWS credentials found. Configure AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY or AWS_PROFILE.",
            code="BEDROCK_NO_CREDENTIALS",
        ) from exc
    except ClientError as exc:
        raise LLMProviderError(
            message=f"Bedrock list_foundation_models failed: {exc}",
            code="BEDROCK_LIST_MODELS_ERROR",
            detail={"error": str(exc)},
        ) from exc

    models = response.get("modelSummaries", [])
    result: list[str] = []
    for m in models:
        if m.get("modelLifecycle", {}).get("status") != "ACTIVE":
            continue
        inference_types = set(m.get("inferenceTypesSupported", []))
        if inference_types == {"PROVISIONED"}:
            continue
        # Cross-region inference profiles require the "us." prefix.
        result.append(f"us.{m['modelId']}")
    return result


def _list_vertexai_models() -> list[str]:
    """Query Google Vertex AI for available generative models.

    Vertex AI returns model names in the format
    ``publishers/google/models/gemini-2.0-flash-001``.  The
    ``supported_actions`` attribute is ``None`` for all Vertex AI models,
    so we filter by name instead: keep models whose short name starts with
    ``gemini`` and exclude embedding models.

    Returns:
        List of short model IDs (e.g. ``gemini-2.0-flash-001``).

    Raises:
        LLMProviderError: If the SDK is not installed or the API call fails.
    """
    try:
        from google import genai
    except ImportError as exc:
        raise LLMProviderError(
            message="google-genai is not installed. Install with: uv sync --extra vertexai",
            code="VERTEXAI_MISSING_DEPENDENCY",
        ) from exc

    settings = get_settings()
    _configure_google_credentials(settings.google_credentials_file)

    try:
        client = genai.Client(
            vertexai=True,
            project=settings.google_project or None,
            location=settings.google_location or None,
        )
        raw_models = list(client.models.list(config={"page_size": 100}))
    except Exception as exc:
        raise LLMProviderError(
            message=f"Vertex AI list models failed: {exc}",
            code="VERTEXAI_LIST_MODELS_ERROR",
            detail={"error": str(exc)},
        ) from exc

    prefix = "publishers/google/models/"
    result: list[str] = []
    for m in raw_models:
        name = m.name or ""
        if name.startswith(prefix):
            name = name[len(prefix) :]
        if not name.startswith("gemini"):
            continue
        if "embedding" in name:
            continue
        result.append(name)

    return sorted(result)


_MODEL_LISTERS: dict[str, Callable[[], list[str]]] = {
    "bedrock": _list_bedrock_models,
    "vertexai": _list_vertexai_models,
}

# ── Public API ───────────────────────────────────────────────────────────


def get_llm_for_provider(
    client_type: str,
    model_id: str,
) -> BaseChatModel:
    """Create an LLM instance for the given provider and model.

    Both parameters are required — the model ID comes from the API request
    body, not from environment variables.

    Args:
        client_type: Provider name ("bedrock" or "vertexai").
        model_id: Model ID (e.g. ``anthropic.claude-sonnet-4-20250514-v1:0``).

    Returns:
        A LangChain BaseChatModel instance.

    Raises:
        LLMProviderError: If the provider is unsupported, model_id is empty,
            or model_id is not in the allowlist.
    """
    if client_type not in _LLM_FACTORIES:
        raise LLMProviderError(
            message=f"Unsupported LLM provider: {client_type}",
            code="UNSUPPORTED_LLM_PROVIDER",
            detail={"provider": client_type, "supported": list(_LLM_FACTORIES.keys())},
        )

    # Validate against model allowlist (empty = no restriction)
    settings = get_settings()
    allowed = settings.allowed_model_ids
    if allowed and model_id and model_id not in allowed:
        raise LLMProviderError(
            message=f"Model '{model_id}' is not in the allowed model list.",
            code="MODEL_NOT_ALLOWED",
            detail={"model_id": model_id, "allowed": allowed},
        )

    factory = _LLM_FACTORIES[client_type]
    return factory(model_id or None)


def list_available_models(client_type: str | None = None) -> dict[str, list[str]]:
    """Query cloud providers for their available models.

    Makes **real API calls** to AWS Bedrock and/or Google Vertex AI.

    Args:
        client_type: Optional filter. ``"bedrock"`` or ``"vertexai"``.
            If ``None``, queries all providers.

    Returns:
        Dict mapping provider names to lists of model IDs.

    Raises:
        LLMProviderError: If the specified provider is unsupported or the
            API call fails.
    """
    if client_type is not None and client_type not in _MODEL_LISTERS:
        raise LLMProviderError(
            message=f"Unsupported LLM provider: {client_type}",
            code="UNSUPPORTED_LLM_PROVIDER",
            detail={"provider": client_type, "supported": list(_MODEL_LISTERS.keys())},
        )

    targets = [client_type] if client_type else list(_MODEL_LISTERS.keys())
    result: dict[str, list[str]] = {}

    for provider in targets:
        lister = _MODEL_LISTERS[provider]
        try:
            result[provider] = lister()
        except LLMProviderError as exc:
            if client_type is not None:
                # User explicitly requested this provider — propagate the error
                raise
            # Listing all providers — skip ones with missing dependencies
            logger.warning(
                "list_models_provider_skipped",
                provider=provider,
                reason=str(exc),
                code=exc.code,
            )

    return result


# ── LLM concurrency limiter ──────────────────────────────────────────────

_llm_semaphore: asyncio.Semaphore | None = None


def _get_llm_semaphore() -> asyncio.Semaphore:
    """Return the global LLM concurrency semaphore (lazy-initialized).

    Limits how many LLM API calls can run simultaneously to prevent
    provider throttling (e.g. Bedrock ``ThrottlingException``).
    """
    global _llm_semaphore
    if _llm_semaphore is None:
        settings = get_settings()
        _llm_semaphore = asyncio.Semaphore(settings.llm_max_concurrency)
        logger.info("llm_semaphore_initialized", max_concurrency=settings.llm_max_concurrency)
    return _llm_semaphore


# ── Retry / fallback helpers ─────────────────────────────────────────────

_RETRYABLE_PATTERNS: tuple[str, ...] = (
    "ThrottlingException",
    "ModelTimeoutException",
    "ServiceUnavailableException",
    "ResourceExhausted",
    "ServiceUnavailable",
    "DeadlineExceeded",
    "ReadTimeout",
    "ConnectTimeout",
    "ConnectionError",
)


def is_retryable_llm_error(exc: BaseException) -> bool:
    """Check whether *exc* is a transient LLM provider error worth retrying.

    Uses string matching on the exception type name and message so that
    provider SDKs (botocore, google-cloud) don't need to be imported.
    """
    exc_type_name = type(exc).__name__
    exc_str = str(exc)
    return any(p in exc_type_name or p in exc_str for p in _RETRYABLE_PATTERNS)


def _log_retry_attempt(retry_state: RetryCallState) -> None:
    """Log each retry attempt as a structured warning."""
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    logger.warning(
        "llm_retry_attempt",
        attempt=retry_state.attempt_number,
        error=str(exc) if exc else None,
        error_type=type(exc).__name__ if exc else None,
        wait_seconds=round(retry_state.next_action.sleep, 2) if retry_state.next_action else None,
    )


def _log_llm_response(response: Any, model_id: str, role: str) -> None:
    """Log rich metadata from an LLM response.

    Extracts token usage, latency, stop reason, and thinking blocks
    from the response metadata.
    """
    usage = getattr(response, "usage_metadata", None) or {}
    response_meta = getattr(response, "response_metadata", None) or {}

    input_tokens = usage.get("input_tokens", 0) if isinstance(usage, dict) else getattr(usage, "input_tokens", 0)
    output_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else getattr(usage, "output_tokens", 0)
    latency_ms = response_meta.get("latency_ms", 0)
    stop_reason = response_meta.get("stop_reason", "")

    # Detect thinking blocks (Claude extended thinking)
    has_thinking = False
    thinking_length = 0
    content = getattr(response, "content", None)
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "thinking":
                has_thinking = True
                thinking_text = block.get("thinking", "")
                thinking_length += len(thinking_text)
                logger.debug(
                    "llm_thinking_preview",
                    model_id=model_id,
                    preview=thinking_text[:200],
                )

    logger.info(
        "llm_invocation_success",
        model_id=model_id,
        role=role,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
        stop_reason=stop_reason,
        has_thinking=has_thinking,
        thinking_length=thinking_length,
    )


def _record_cost_safe(response: Any, model_id: str, session_id: str, user_id: str) -> None:
    """Record token usage for cost tracking, failing silently on errors."""
    try:
        from src.integrations.cost_tracker import record_token_usage

        usage = getattr(response, "usage_metadata", None) or {}
        input_tokens = usage.get("input_tokens", 0) if isinstance(usage, dict) else getattr(usage, "input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else getattr(usage, "output_tokens", 0)
        if input_tokens or output_tokens:
            record_token_usage(session_id, user_id, model_id, input_tokens, output_tokens)
    except Exception as exc:
        logger.warning("cost_tracking_failed", error=str(exc))


async def invoke_llm_with_fallback(
    prompt: Runnable[Any, Any],
    invoke_kwargs: dict[str, Any],
    client_type: str,
    model_id: str,
    fallback_model_id: str | None = None,
    max_retries: int = 3,
    session_id: str = "",
    user_id: str = "",
) -> Any:
    """Invoke an LLM chain with retry and optional fallback model.

    Builds ``prompt | llm`` for the primary model and retries up to
    *max_retries* times with exponential jitter backoff on transient
    errors.  If all retries fail and *fallback_model_id* is provided,
    repeats the same process with the fallback model.

    Args:
        prompt: LangChain prompt runnable (e.g. ``RESEARCH_PROMPT``).
        invoke_kwargs: Arguments forwarded to ``chain.ainvoke()``.
        client_type: Provider name (``"bedrock"`` or ``"vertexai"``).
        model_id: Primary model ID.
        fallback_model_id: Optional fallback model ID.
        max_retries: Max attempts per model (default 3).
        session_id: Optional session ID for cost tracking.
        user_id: Optional user ID for cost tracking.

    Returns:
        The LLM response object.

    Raises:
        LLMProviderError: If all models exhaust their retries, with a
            user-friendly message and code ``LLM_ALL_MODELS_EXHAUSTED``.
    """
    models: list[tuple[str, str]] = [(model_id, "primary")]
    if fallback_model_id:
        models.append((fallback_model_id, "fallback"))

    last_exc: BaseException | None = None

    for mid, role in models:
        llm = get_llm_for_provider(client_type, mid)
        chain = prompt | llm

        @retry(
            retry=retry_if_exception(is_retryable_llm_error),
            stop=stop_after_attempt(max_retries),
            wait=wait_exponential_jitter(initial=1, max=30, jitter=5),
            before_sleep=_log_retry_attempt,
            reraise=True,
        )
        async def _invoke(_chain: Runnable[Any, Any] = chain) -> Any:
            async with _get_llm_semaphore():
                return await _chain.ainvoke(invoke_kwargs)

        try:
            response = await _invoke()
            _log_llm_response(response, mid, role)
            # Record cost if session tracking is active
            if session_id:
                _record_cost_safe(response, mid, session_id, user_id)
            return response
        except Exception as exc:
            last_exc = exc
            logger.error(
                "llm_invocation_failed",
                model_id=mid,
                role=role,
                error=str(exc),
                error_type=type(exc).__name__,
            )
            if not is_retryable_llm_error(exc):
                raise
            logger.warning(
                "llm_model_exhausted",
                model_id=mid,
                role=role,
                error=str(exc),
            )

    raise LLMProviderError(
        message="Service temporarily unavailable. Please try again later or contact the administrator.",
        code="LLM_ALL_MODELS_EXHAUSTED",
        detail={
            "provider": client_type,
            "primary_model": model_id,
            "fallback_model": fallback_model_id,
            "last_error": str(last_exc),
        },
    )
