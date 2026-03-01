"""Unit tests for integration modules."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.core.exceptions import LLMProviderError
from src.integrations.llm import (
    get_llm_for_provider,
    invoke_llm_with_fallback,
    is_retryable_llm_error,
    list_available_models,
)
from src.integrations.redis import close_redis_client, get_redis_client


class TestRedisIntegration:
    """Tests for the Redis client integration."""

    def test_get_redis_client_returns_client(self) -> None:
        """Should return an async Redis client."""
        import src.integrations.redis as redis_mod

        # Reset singleton
        redis_mod._redis_client = None

        from src.config import Settings

        settings = Settings(redis_url="redis://localhost:6379/0", _env_file=None)  # type: ignore[call-arg]
        with patch("src.integrations.redis.get_settings", return_value=settings):
            client = get_redis_client()
        assert client is not None

        # Second call should return same client
        client2 = get_redis_client()
        assert client is client2

        # Cleanup
        redis_mod._redis_client = None

    @pytest.mark.asyncio
    async def test_close_redis_client(self) -> None:
        """Should close and reset the client."""
        import src.integrations.redis as redis_mod

        mock_client = MagicMock()
        mock_client.aclose = MagicMock(return_value=None)

        # Make aclose a coroutine
        from unittest.mock import AsyncMock

        mock_client.aclose = AsyncMock()

        redis_mod._redis_client = mock_client
        await close_redis_client()
        assert redis_mod._redis_client is None
        mock_client.aclose.assert_called_once()


class TestBedrockIntegration:
    """Tests for the Bedrock integration."""

    def test_get_embeddings_returns_bedrock_embeddings(self) -> None:
        """Should return a BedrockEmbeddings instance."""
        from src.config import Settings

        settings = Settings(
            bedrock_embedding_model_id="test-embed",
            aws_region="us-east-1",
            aws_endpoint_url=None,
            _env_file=None,  # type: ignore[call-arg]
        )

        from src.integrations.bedrock import get_embeddings

        get_embeddings.cache_clear()

        with patch("src.integrations.bedrock.get_settings", return_value=settings):
            embeddings = get_embeddings()
        assert embeddings is not None

        get_embeddings.cache_clear()


class TestLLMFactory:
    """Tests for the provider-agnostic LLM factory."""

    def test_get_llm_for_provider_bedrock(self) -> None:
        """Should create a ChatBedrock instance for bedrock provider."""
        from src.config import Settings

        settings = Settings(
            aws_region="us-east-1",
            _env_file=None,  # type: ignore[call-arg]
        )

        with patch("src.integrations.llm.get_settings", return_value=settings):
            llm = get_llm_for_provider("bedrock", "us.anthropic.claude-sonnet-4-20250514-v1:0")
        assert llm is not None

    def test_get_llm_for_provider_missing_model_id_raises_error(self) -> None:
        """Should raise LLMProviderError when model_id is empty."""
        with pytest.raises(LLMProviderError, match="model_id is required"):
            get_llm_for_provider("bedrock", "")

    def test_get_llm_for_provider_model_allowed(self) -> None:
        """Should succeed when model_id is in the allowlist."""
        from src.config import Settings

        settings = Settings(
            aws_region="us-east-1",
            allowed_model_ids_raw="us.anthropic.claude-sonnet-4-20250514-v1:0|other-model",
            _env_file=None,  # type: ignore[call-arg]
        )

        with patch("src.integrations.llm.get_settings", return_value=settings):
            llm = get_llm_for_provider("bedrock", "us.anthropic.claude-sonnet-4-20250514-v1:0")
        assert llm is not None

    def test_get_llm_for_provider_model_not_allowed(self) -> None:
        """Should raise LLMProviderError when model_id is not in the allowlist."""
        from src.config import Settings

        settings = Settings(
            aws_region="us-east-1",
            allowed_model_ids_raw="allowed-model-only",
            _env_file=None,  # type: ignore[call-arg]
        )

        with patch("src.integrations.llm.get_settings", return_value=settings):
            with pytest.raises(LLMProviderError, match="not in the allowed model list"):
                get_llm_for_provider("bedrock", "us.anthropic.claude-sonnet-4-20250514-v1:0")

    def test_get_llm_for_provider_empty_allowlist_permits_all(self) -> None:
        """Should allow any model when the allowlist is empty."""
        from src.config import Settings

        settings = Settings(
            aws_region="us-east-1",
            allowed_model_ids_raw="",
            _env_file=None,  # type: ignore[call-arg]
        )

        with patch("src.integrations.llm.get_settings", return_value=settings):
            llm = get_llm_for_provider("bedrock", "us.anthropic.claude-sonnet-4-20250514-v1:0")
        assert llm is not None

    def test_get_llm_for_provider_unsupported_raises_error(self) -> None:
        """Should raise LLMProviderError for unsupported providers."""
        with pytest.raises(LLMProviderError, match="Unsupported LLM provider"):
            get_llm_for_provider("openai", "some-model")

    def test_get_llm_for_provider_vertexai_missing_dependency(self) -> None:
        """Should raise LLMProviderError when google-genai package is missing."""
        with patch.dict("sys.modules", {"langchain_google_genai": None}):
            with pytest.raises(LLMProviderError, match="langchain-google-genai is not installed"):
                get_llm_for_provider("vertexai", "gemini-2.0-flash")

    def test_list_available_models_all(self) -> None:
        """Should query both providers and return models."""
        import src.integrations.llm as llm_mod

        mock_bedrock_models = ["us.anthropic.claude-sonnet-4-20250514-v1:0"]
        mock_vertexai_models = ["gemini-2.0-flash"]

        original_listers = llm_mod._MODEL_LISTERS.copy()
        llm_mod._MODEL_LISTERS["bedrock"] = lambda: mock_bedrock_models
        llm_mod._MODEL_LISTERS["vertexai"] = lambda: mock_vertexai_models
        try:
            models = list_available_models()
        finally:
            llm_mod._MODEL_LISTERS.update(original_listers)

        assert "bedrock" in models
        assert "vertexai" in models
        assert models["bedrock"] == mock_bedrock_models
        assert models["vertexai"] == mock_vertexai_models

    def test_list_available_models_filtered(self) -> None:
        """Should query only the specified provider."""
        import src.integrations.llm as llm_mod

        mock_models = ["us.anthropic.claude-sonnet-4-20250514-v1:0"]

        original_lister = llm_mod._MODEL_LISTERS["bedrock"]
        llm_mod._MODEL_LISTERS["bedrock"] = lambda: mock_models
        try:
            models = list_available_models("bedrock")
        finally:
            llm_mod._MODEL_LISTERS["bedrock"] = original_lister

        assert "bedrock" in models
        assert "vertexai" not in models
        assert models["bedrock"] == mock_models

    def test_list_available_models_skips_unavailable_provider(self) -> None:
        """Should skip providers with missing dependencies when listing all."""
        import src.integrations.llm as llm_mod

        mock_bedrock_models = ["us.anthropic.claude-sonnet-4-20250514-v1:0"]

        def _raise_missing() -> list[str]:
            raise LLMProviderError(
                message="google-genai is not installed",
                code="VERTEXAI_MISSING_DEPENDENCY",
            )

        original_listers = llm_mod._MODEL_LISTERS.copy()
        llm_mod._MODEL_LISTERS["bedrock"] = lambda: mock_bedrock_models
        llm_mod._MODEL_LISTERS["vertexai"] = _raise_missing
        try:
            models = list_available_models()
        finally:
            llm_mod._MODEL_LISTERS.update(original_listers)

        assert "bedrock" in models
        assert "vertexai" not in models

    def test_list_available_models_raises_when_explicit_provider_fails(self) -> None:
        """Should propagate error when an explicitly requested provider fails."""
        import src.integrations.llm as llm_mod

        def _raise_missing() -> list[str]:
            raise LLMProviderError(
                message="google-genai is not installed",
                code="VERTEXAI_MISSING_DEPENDENCY",
            )

        original_lister = llm_mod._MODEL_LISTERS["vertexai"]
        llm_mod._MODEL_LISTERS["vertexai"] = _raise_missing
        try:
            with pytest.raises(LLMProviderError, match="google-genai is not installed"):
                list_available_models("vertexai")
        finally:
            llm_mod._MODEL_LISTERS["vertexai"] = original_lister

    def test_list_available_models_unsupported_raises_error(self) -> None:
        """Should raise LLMProviderError for unsupported provider filter."""
        with pytest.raises(LLMProviderError, match="Unsupported LLM provider"):
            list_available_models("openai")

    def test_list_bedrock_models_no_credentials(self) -> None:
        """Should raise LLMProviderError when AWS credentials are missing."""
        from botocore.exceptions import NoCredentialsError

        mock_client = MagicMock()
        mock_client.list_foundation_models.side_effect = NoCredentialsError()

        with (
            patch("src.integrations.llm.get_settings") as mock_settings,
            patch("boto3.client", return_value=mock_client),
        ):
            mock_settings.return_value.aws_region = "us-east-1"
            mock_settings.return_value.bedrock_endpoint_url = None

            from src.integrations.llm import _list_bedrock_models

            with pytest.raises(LLMProviderError, match="No AWS credentials found"):
                _list_bedrock_models()

    def test_list_vertexai_models_missing_dependency(self) -> None:
        """Should raise LLMProviderError when google-genai is not installed."""
        with patch.dict("sys.modules", {"google": None, "google.genai": None}):
            from src.integrations.llm import _list_vertexai_models

            with pytest.raises(LLMProviderError, match="google-genai is not installed"):
                _list_vertexai_models()


class TestIsRetryableLlmError:
    """Tests for the is_retryable_llm_error helper."""

    @pytest.mark.parametrize(
        "exc",
        [
            Exception("ThrottlingException: Rate exceeded"),
            Exception("ResourceExhausted: quota limit"),
            Exception("ServiceUnavailable: try again"),
            Exception("DeadlineExceeded: timeout"),
            Exception("ReadTimeout: connection timed out"),
            Exception("ConnectTimeout: could not connect"),
            Exception("ConnectionError: reset by peer"),
        ],
    )
    def test_retryable_errors_by_message(self, exc: Exception) -> None:
        """Should identify transient errors by message content."""
        assert is_retryable_llm_error(exc) is True

    def test_retryable_error_by_type_name(self) -> None:
        """Should identify transient errors by exception type name."""

        class ThrottlingExceptionError(Exception):
            pass

        # The type name "ThrottlingExceptionError" contains "ThrottlingException"
        assert is_retryable_llm_error(ThrottlingExceptionError("rate limit")) is True

    def test_non_retryable_error(self) -> None:
        """Should return False for non-transient errors."""
        assert is_retryable_llm_error(ValueError("bad input")) is False

    def test_non_retryable_auth_error(self) -> None:
        """Should return False for authentication errors."""
        assert is_retryable_llm_error(PermissionError("access denied")) is False


class TestInvokeLlmWithFallback:
    """Tests for invoke_llm_with_fallback retry + fallback logic."""

    @pytest.mark.asyncio
    async def test_success_on_first_attempt(self) -> None:
        """Should return response on first successful call."""
        mock_response = MagicMock()
        mock_response.content = "success"
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)

        mock_prompt = MagicMock()
        mock_chain = MagicMock()
        mock_chain.ainvoke = AsyncMock(return_value=mock_response)
        mock_prompt.__or__ = MagicMock(return_value=mock_chain)

        with patch("src.integrations.llm.get_llm_for_provider", return_value=mock_llm):
            result = await invoke_llm_with_fallback(
                prompt=mock_prompt,
                invoke_kwargs={"topic": "test"},
                client_type="bedrock",
                model_id="model-v1",
            )

        assert result.content == "success"

    @pytest.mark.asyncio
    async def test_retry_then_success(self) -> None:
        """Should retry on transient error and succeed."""
        mock_response = MagicMock()
        mock_response.content = "success after retry"
        mock_chain = MagicMock()
        mock_chain.ainvoke = AsyncMock(side_effect=[Exception("ThrottlingException"), mock_response])

        mock_prompt = MagicMock()
        mock_prompt.__or__ = MagicMock(return_value=mock_chain)
        mock_llm = MagicMock()

        with patch("src.integrations.llm.get_llm_for_provider", return_value=mock_llm):
            result = await invoke_llm_with_fallback(
                prompt=mock_prompt,
                invoke_kwargs={"topic": "test"},
                client_type="bedrock",
                model_id="model-v1",
                max_retries=3,
            )

        assert result.content == "success after retry"

    @pytest.mark.asyncio
    async def test_primary_exhausted_fallback_succeeds(self) -> None:
        """Should fall back to secondary model when primary exhausts retries."""
        mock_response = MagicMock()
        mock_response.content = "fallback success"

        throttle_exc = Exception("ThrottlingException: rate limit")

        # Primary chain always fails, fallback chain succeeds
        primary_chain = MagicMock()
        primary_chain.ainvoke = AsyncMock(side_effect=throttle_exc)
        fallback_chain = MagicMock()
        fallback_chain.ainvoke = AsyncMock(return_value=mock_response)

        mock_prompt = MagicMock()
        chains = [primary_chain, fallback_chain]
        call_count = 0

        def or_side_effect(llm: MagicMock) -> MagicMock:
            nonlocal call_count
            chain = chains[call_count]
            call_count += 1
            return chain

        mock_prompt.__or__ = MagicMock(side_effect=or_side_effect)
        mock_llm = MagicMock()

        with patch("src.integrations.llm.get_llm_for_provider", return_value=mock_llm):
            result = await invoke_llm_with_fallback(
                prompt=mock_prompt,
                invoke_kwargs={"topic": "test"},
                client_type="bedrock",
                model_id="primary-model",
                fallback_model_id="fallback-model",
                max_retries=2,
            )

        assert result.content == "fallback success"

    @pytest.mark.asyncio
    async def test_all_models_exhausted(self) -> None:
        """Should raise LLMProviderError when all models exhaust retries."""
        throttle_exc = Exception("ThrottlingException: rate limit")

        mock_chain = MagicMock()
        mock_chain.ainvoke = AsyncMock(side_effect=throttle_exc)

        mock_prompt = MagicMock()
        mock_prompt.__or__ = MagicMock(return_value=mock_chain)
        mock_llm = MagicMock()

        with patch("src.integrations.llm.get_llm_for_provider", return_value=mock_llm):
            with pytest.raises(LLMProviderError, match="Service temporarily unavailable") as exc_info:
                await invoke_llm_with_fallback(
                    prompt=mock_prompt,
                    invoke_kwargs={"topic": "test"},
                    client_type="bedrock",
                    model_id="primary-model",
                    fallback_model_id="fallback-model",
                    max_retries=1,
                )

        assert exc_info.value.code == "LLM_ALL_MODELS_EXHAUSTED"

    @pytest.mark.asyncio
    async def test_non_retryable_raises_immediately(self) -> None:
        """Should raise non-retryable errors immediately without retry."""
        mock_chain = MagicMock()
        mock_chain.ainvoke = AsyncMock(side_effect=ValueError("bad input"))

        mock_prompt = MagicMock()
        mock_prompt.__or__ = MagicMock(return_value=mock_chain)
        mock_llm = MagicMock()

        with patch("src.integrations.llm.get_llm_for_provider", return_value=mock_llm):
            with pytest.raises(ValueError, match="bad input"):
                await invoke_llm_with_fallback(
                    prompt=mock_prompt,
                    invoke_kwargs={"topic": "test"},
                    client_type="bedrock",
                    model_id="model-v1",
                    fallback_model_id="fallback-model",
                    max_retries=3,
                )

        # Should have only been called once (no retry for non-retryable)
        assert mock_chain.ainvoke.call_count == 1

    @pytest.mark.asyncio
    async def test_no_fallback_single_model_exhausted(self) -> None:
        """Should raise LLMProviderError when single model exhausts retries with no fallback."""
        throttle_exc = Exception("ResourceExhausted: quota")

        mock_chain = MagicMock()
        mock_chain.ainvoke = AsyncMock(side_effect=throttle_exc)

        mock_prompt = MagicMock()
        mock_prompt.__or__ = MagicMock(return_value=mock_chain)
        mock_llm = MagicMock()

        with patch("src.integrations.llm.get_llm_for_provider", return_value=mock_llm):
            with pytest.raises(LLMProviderError, match="Service temporarily unavailable") as exc_info:
                await invoke_llm_with_fallback(
                    prompt=mock_prompt,
                    invoke_kwargs={"topic": "test"},
                    client_type="vertexai",
                    model_id="gemini-model",
                    max_retries=1,
                )

        assert exc_info.value.code == "LLM_ALL_MODELS_EXHAUSTED"
        assert exc_info.value.detail["fallback_model"] is None
