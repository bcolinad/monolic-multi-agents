"""Unit tests for integration modules."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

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

    def test_get_llm_returns_chat_bedrock(self) -> None:
        """Should return a ChatBedrock instance."""
        from src.config import Settings

        settings = Settings(
            bedrock_model_id="test-model",
            aws_region="us-east-1",
            aws_endpoint_url=None,
            _env_file=None,  # type: ignore[call-arg]
        )

        # Clear lru_cache
        from src.integrations.bedrock import get_llm

        get_llm.cache_clear()

        with patch("src.integrations.bedrock.get_settings", return_value=settings):
            llm = get_llm()
        assert llm is not None

        # Cleanup
        get_llm.cache_clear()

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
