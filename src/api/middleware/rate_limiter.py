"""Shared rate limiter instance.

Separated into its own module to avoid circular imports between
``src.app`` and route modules.
"""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
