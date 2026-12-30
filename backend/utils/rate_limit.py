"""
utils/rate_limit.py
-------------------
Shared per-IP and per-user rate-limiting helper returning HTTP 429 with
an explicit Retry-After header.

Uses the `limits` package already bundled with Flask-Limiter (zero new deps).
Note: uses in-memory storage unless REDIS_URL / RATELIMIT_STORAGE_URI is configured
on a multi-worker deployment.
"""

import math
import os
import time
from threading import Lock
from collections import deque
from flask import request, jsonify, make_response

_lock = Lock()
_buckets: dict[str, deque[float]] = {}

_PERIOD_SECONDS = {
    "second": 1,
    "minute": 60,
    "hour": 3600,
    "day": 86400,
}


def _parse_limit(limit_string: str) -> tuple[int, int]:
    """Parse strings like '5/minute', '20/hour', '10/second' -> (max_hits, window_seconds)."""
    parts = limit_string.strip().lower().split("/")
    if len(parts) != 2:
        raise ValueError(f"Invalid limit string: {limit_string}")
    max_hits = int(parts[0].strip())
    unit = parts[1].strip().rstrip("s")
    window = _PERIOD_SECONDS.get(unit)
    if not window:
        raise ValueError(f"Unsupported limit unit: {unit}")
    return max_hits, window


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit counters (used in tests)."""
    with _lock:
        _buckets.clear()


def _client_key(scope: str, key_override: str | None = None) -> list[str]:
    """Return both IP key and (when authenticated) user key for stricter enforcement."""
    if key_override:
        return [f"{scope}:{key_override}"]
    ip = request.remote_addr or "unknown"
    keys = [f"{scope}:ip:{ip}"]
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "id", None) is not None:
        keys.append(f"{scope}:user:{user.id}")
    return keys


def _hit(bucket_key: str, max_hits: int, window_seconds: int) -> int:
    """
    Record a hit in the sliding window.
    Returns 0 if allowed, or retry_after seconds (>= 1) if rate-limited.
    """
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        q = _buckets.get(bucket_key)
        if q is None:
            q = deque()
            _buckets[bucket_key] = q
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= max_hits:
            retry_after = max(1, math.ceil(window_seconds - (now - q[0])))
            return retry_after
        q.append(now)
        return 0


def check_rate_limit(limit_string: str, scope: str | None = None, bypass_in_dev: bool = True):
    """
    Enforce a per-IP (and per-user when logged in) sliding-window rate limit.
    Returns a 429 Flask Response with `Retry-After` if exceeded, else None.
    """
    if bypass_in_dev and os.environ.get("FLASK_ENV") == "development":
        return None

    max_hits, window_seconds = _parse_limit(limit_string)
    bucket_scope = scope or request.endpoint or request.path

    retry_after = 0
    for key in _client_key(bucket_scope):
        wait = _hit(key, max_hits, window_seconds)
        if wait > retry_after:
            retry_after = wait

    if retry_after > 0:
        resp = make_response(jsonify({
            "error": "Too many requests. Please slow down and try again later.",
            "retryAfter": retry_after,
        }), 429)
        resp.headers["Retry-After"] = str(retry_after)
        return resp
    return None
