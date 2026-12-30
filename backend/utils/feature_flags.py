"""
utils/feature_flags.py
----------------------
Lightweight env-backed feature flags (zero new dependencies, zero DB change).
New features default to OFF so they can be shipped safely and toggled off
without a code deploy by changing environment variables on Render.

Usage:
    from utils.feature_flags import is_enabled
    if is_enabled("new_search_ui"):
        ...

Env vars:
    FEATURE_NEW_SEARCH_UI=true
    or FEATURE_FLAGS='{"new_search_ui": true}'
"""

import json
import os


PUBLIC_FLAG_NAMES = (
    "new_search_ui",
    "event_waitlist",
    "ai_assistant",
)


def _truthy(val) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in ("1", "true", "yes", "on")


def _load_json_flags() -> dict:
    raw = os.environ.get("FEATURE_FLAGS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def is_enabled(flag_name: str, default: bool = False) -> bool:
    """Return True if the named feature flag is explicitly enabled."""
    if not flag_name:
        return default
    env_key = f"FEATURE_{flag_name.upper()}"
    if env_key in os.environ:
        return _truthy(os.environ.get(env_key))
    json_flags = _load_json_flags()
    if flag_name in json_flags:
        return _truthy(json_flags[flag_name])
    return default


def get_public_flags() -> dict[str, bool]:
    """Return boolean values only for explicitly allowlisted public flags."""
    return {name: is_enabled(name, default=False) for name in PUBLIC_FLAG_NAMES}

