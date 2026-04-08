"""
BPK Hub — In-Memory TTL Cache

Simple TTL cache for KAMIS price data.
Replaces Redis for single-instance deployments.
If multi-instance scaling is needed later, swap this for Redis.
"""
import time
import threading
from typing import Any

_lock = threading.Lock()
_store: dict[str, tuple[float, Any]] = {}  # key → (expires_at, value)
_fallback: dict[str, Any] = {}  # key → value (no expiry)


def cache_get(key: str) -> Any | None:
    """Get a value from the TTL cache. Returns None if expired or missing."""
    with _lock:
        entry = _store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            del _store[key]
            return None
        return value


def cache_set(key: str, value: Any, ttl: int = 300) -> None:
    """Set a value in the TTL cache with TTL in seconds."""
    with _lock:
        _store[key] = (time.monotonic() + ttl, value)


def fallback_get(key: str) -> Any | None:
    """Get from the permanent fallback store."""
    with _lock:
        return _fallback.get(key)


def fallback_set(key: str, value: Any) -> None:
    """Set in the permanent fallback store (no expiry)."""
    with _lock:
        _fallback[key] = value


def cache_clear() -> None:
    """Clear all caches. Useful for testing."""
    with _lock:
        _store.clear()
        _fallback.clear()
