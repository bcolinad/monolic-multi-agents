"""DeepEval test fixtures.

Ensures ``DEEPEVAL_API_KEY`` is present in ``os.environ`` so that DeepEval
can push results to the Confident AI dashboard.  When running from a ``.env``
file, the key is loaded into ``settings`` but not necessarily into
``os.environ`` — this fixture bridges the gap.
"""

from __future__ import annotations

import os

import pytest

from src.config import get_settings


@pytest.fixture(autouse=True, scope="session")
def _forward_deepeval_api_key() -> None:
    """Forward DEEPEVAL_API_KEY from settings to os.environ."""
    settings = get_settings()
    if settings.deepeval_api_key:
        os.environ["DEEPEVAL_API_KEY"] = settings.deepeval_api_key
