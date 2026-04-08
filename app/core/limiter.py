"""
BPK Hub — Rate Limiter (shared singleton).
Import `limiter` from here in both main.py and any router that needs @limiter.limit().
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings

settings = get_settings()

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.RATE_LIMIT_DEFAULT],
)
