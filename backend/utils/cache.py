"""
utils/cache.py
--------------
Lightweight in-process response cache using SHA-256 keying.
No Redis, no external dependencies — uses Python's built-in functools.lru_cache
and time-based TTL via a simple dict.

Designed for caching expensive DB query responses (public stats, college lists,
event lists) that are safe to serve slightly stale for a short window.

Usage:
    from utils.cache import response_cache

    # In a Flask route:
    cached = response_cache.get("public_stats")
    if cached:
        return jsonify(cached), 200

    data = expensive_query()
    response_cache.set("public_stats", data, ttl_seconds=120)
    return jsonify(data), 200

    # Or use the decorator form:
    @response_cache.cached("public_colleges", ttl_seconds=60)
    def build_colleges_payload():
        return [c.to_dict() for c in College.query.filter_by(status='APPROVED').all()]
"""

import hashlib
import json
import time
from functools import wraps
from threading import Lock
from typing import Any


class _InMemoryCache:
    """
    Thread-safe in-process TTL cache.
    Entries expire after `ttl_seconds` seconds and are lazily evicted on access.
    """

    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}  # key → (value, expire_at)
        self._lock = Lock()

    # ── Core operations ────────────────────────────────────────────────────

    def get(self, key: str) -> Any | None:
        """Return the cached value, or None if missing / expired."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expire_at = entry
            if time.monotonic() > expire_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        """Store a value with a TTL (seconds). Thread-safe."""
        with self._lock:
            self._store[key] = (value, time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> None:
        """Explicitly invalidate a cache entry."""
        with self._lock:
            self._store.pop(key, None)

    def delete_prefix(self, prefix: str) -> int:
        """Delete all cache keys starting with `prefix`. Returns removed count."""
        with self._lock:
            keys = [k for k in self._store if k.startswith(prefix)]
            for k in keys:
                del self._store[k]
            return len(keys)

    def invalidate_public_caches(self) -> None:
        """Invalidate all public listing/stats cache entries after a write."""
        self.delete_prefix("public_events")
        self.delete_prefix("public_colleges")
        self.delete("public_stats")

    def clear(self) -> None:
        """Wipe the entire cache (useful in tests)."""
        with self._lock:
            self._store.clear()

    def purge_expired(self) -> int:
        """Remove all expired entries. Returns the number of entries removed."""
        now = time.monotonic()
        removed = 0
        with self._lock:
            expired_keys = [k for k, (_, exp) in self._store.items() if now > exp]
            for k in expired_keys:
                del self._store[k]
                removed += 1
        return removed

    # ── SHA-256 keying helper ──────────────────────────────────────────────

    @staticmethod
    def make_key(*parts: str) -> str:
        """
        Derive a deterministic cache key from one or more string parts using SHA-256.
        Example: make_key("public_events", "college_id=5") → "a3f8..."
        """
        raw = "|".join(str(p) for p in parts)
        return hashlib.sha256(raw.encode()).hexdigest()

    # ── Decorator form ─────────────────────────────────────────────────────

    def cached(self, key: str, ttl_seconds: int = 60):
        """
        Decorator: cache the return value of a function.

            @response_cache.cached("public_stats", ttl_seconds=120)
            def build_stats():
                return {...}

        The function must be called with no arguments (or all arguments baked in).
        """
        def decorator(fn):
            @wraps(fn)
            def wrapper(*args, **kwargs):
                hit = self.get(key)
                if hit is not None:
                    return hit
                result = fn(*args, **kwargs)
                self.set(key, result, ttl_seconds=ttl_seconds)
                return result
            return wrapper
        return decorator


# ── Singleton ──────────────────────────────────────────────────────────────
# Import and use directly:   from utils.cache import response_cache
response_cache = _InMemoryCache()
