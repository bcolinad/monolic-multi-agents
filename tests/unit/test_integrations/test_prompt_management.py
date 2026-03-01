"""Unit tests for cloud-based prompt management."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.integrations.prompt_management import get_prompt


class TestGetPrompt:
    """Tests for the prompt retrieval fallback chain."""

    @pytest.mark.asyncio
    async def test_returns_cached_prompt(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value="cached system prompt")
        with patch("src.integrations.redis.get_redis_client", return_value=mock_redis):
            result = await get_prompt("research_system", "bedrock", "local fallback")
        assert result == "cached system prompt"

    @pytest.mark.asyncio
    async def test_returns_cloud_prompt_on_cache_miss(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock()

        mock_settings = MagicMock()
        mock_settings.bedrock_prompt_management_enabled = True
        mock_settings.aws_region = "us-east-1"
        mock_settings.aws_endpoint_url = None
        mock_settings.bedrock_prompt_ids = {"research_system": "PROMPT-ID-123"}

        mock_bedrock = MagicMock()
        mock_bedrock.get_prompt.return_value = {
            "variants": [{"templateConfiguration": {"text": {"text": "cloud prompt content"}}}]
        }

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
            patch("boto3.client", return_value=mock_bedrock),
        ):
            result = await get_prompt("research_system", "bedrock", "local fallback")
        assert result == "cloud prompt content"
        mock_bedrock.get_prompt.assert_called_once_with(promptIdentifier="PROMPT-ID-123")

    @pytest.mark.asyncio
    async def test_resolves_id_via_list_prompts_when_not_in_config(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock()

        mock_settings = MagicMock()
        mock_settings.bedrock_prompt_management_enabled = True
        mock_settings.aws_region = "us-east-1"
        mock_settings.aws_endpoint_url = None
        mock_settings.bedrock_prompt_ids = {}  # No pre-configured IDs

        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {
                "promptSummaries": [
                    {"name": "research_system", "id": "LISTED-ID-456", "arn": "arn:aws:..."},
                ]
            }
        ]

        mock_bedrock = MagicMock()
        mock_bedrock.get_paginator.return_value = mock_paginator
        mock_bedrock.get_prompt.return_value = {
            "variants": [{"templateConfiguration": {"text": {"text": "listed prompt content"}}}]
        }

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
            patch("boto3.client", return_value=mock_bedrock),
        ):
            result = await get_prompt("research_system", "bedrock", "local fallback")
        assert result == "listed prompt content"
        mock_bedrock.get_prompt.assert_called_once_with(promptIdentifier="LISTED-ID-456")

    @pytest.mark.asyncio
    async def test_returns_local_fallback_on_all_failures(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=Exception("redis down"))

        mock_settings = MagicMock()
        mock_settings.bedrock_prompt_management_enabled = False

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
        ):
            result = await get_prompt("research_system", "bedrock", "local fallback")
        assert result == "local fallback"

    @pytest.mark.asyncio
    async def test_returns_fallback_when_prompt_id_not_found(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)

        mock_settings = MagicMock()
        mock_settings.bedrock_prompt_management_enabled = True
        mock_settings.aws_region = "us-east-1"
        mock_settings.aws_endpoint_url = None
        mock_settings.bedrock_prompt_ids = {}  # No configured IDs

        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [{"promptSummaries": []}]

        mock_bedrock = MagicMock()
        mock_bedrock.get_paginator.return_value = mock_paginator

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
            patch("boto3.client", return_value=mock_bedrock),
        ):
            result = await get_prompt("unknown_prompt", "bedrock", "local fallback")
        assert result == "local fallback"
        mock_bedrock.get_prompt.assert_not_called()

    @pytest.mark.asyncio
    async def test_vertexai_returns_cloud_prompt_via_client(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock()

        mock_settings = MagicMock()
        mock_settings.vertexai_prompt_management_enabled = True
        mock_settings.google_project = "my-project"
        mock_settings.google_location = "us-central1"
        mock_settings.vertexai_prompt_ids = {"research_system": "VTXAI-ID-123"}

        # Mock the prompt object returned by client.prompts.get()
        mock_part = MagicMock()
        mock_part.text = "vertex ai prompt content"
        mock_content = MagicMock()
        mock_content.parts = [mock_part]
        mock_prompt_data = MagicMock()
        mock_prompt_data.contents = [mock_content]
        mock_prompt_data.system_instruction = None
        mock_prompt_obj = MagicMock()
        mock_prompt_obj.prompt_data = mock_prompt_data

        mock_client = MagicMock()
        mock_client.prompts.get.return_value = mock_prompt_obj

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
            patch("vertexai.Client", return_value=mock_client),
        ):
            result = await get_prompt("research_system", "vertexai", "local fallback")
        assert result == "vertex ai prompt content"
        mock_client.prompts.get.assert_called_once_with(prompt_id="VTXAI-ID-123")

    @pytest.mark.asyncio
    async def test_vertexai_resolves_id_via_list_by_display_name(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock()

        mock_settings = MagicMock()
        mock_settings.vertexai_prompt_management_enabled = True
        mock_settings.google_project = "my-project"
        mock_settings.google_location = "us-central1"
        mock_settings.vertexai_prompt_ids = {}  # No pre-configured IDs

        # Mock list() returning a ref
        mock_ref = MagicMock()
        mock_ref.prompt_id = "LISTED-VTXAI-456"

        # Mock get() returning a prompt with dataset.display_name
        mock_dataset = MagicMock()
        mock_dataset.display_name = "research_system"
        mock_part = MagicMock()
        mock_part.text = "listed vertex content"
        mock_content = MagicMock()
        mock_content.parts = [mock_part]
        mock_prompt_data = MagicMock()
        mock_prompt_data.contents = [mock_content]
        mock_prompt_data.system_instruction = None
        mock_prompt_obj = MagicMock()
        mock_prompt_obj.prompt_data = mock_prompt_data
        mock_prompt_obj.dataset = mock_dataset

        mock_client = MagicMock()
        mock_client.prompts.list.return_value = [mock_ref]
        mock_client.prompts.get.return_value = mock_prompt_obj

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
            patch("vertexai.Client", return_value=mock_client),
        ):
            result = await get_prompt("research_system", "vertexai", "local fallback")
        assert result == "listed vertex content"

    @pytest.mark.asyncio
    async def test_redis_write_failure_is_silent(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(side_effect=Exception("redis write error"))

        mock_settings = MagicMock()
        mock_settings.bedrock_prompt_management_enabled = True
        mock_settings.aws_region = "us-east-1"
        mock_settings.aws_endpoint_url = None
        mock_settings.bedrock_prompt_ids = {"research_system": "PROMPT-ID-789"}

        mock_bedrock = MagicMock()
        mock_bedrock.get_prompt.return_value = {
            "variants": [{"templateConfiguration": {"text": {"text": "cloud content"}}}]
        }

        with (
            patch("src.integrations.redis.get_redis_client", return_value=mock_redis),
            patch("src.integrations.prompt_management.get_settings", return_value=mock_settings),
            patch("boto3.client", return_value=mock_bedrock),
        ):
            result = await get_prompt("research_system", "bedrock", "fallback")
        # Should still return cloud content despite cache write failure
        assert result == "cloud content"
