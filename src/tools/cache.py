"""Tool result cache — TTL-based in-memory cache to deduplicate identical tool calls."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from loguru import logger

_DEFAULT_TTL = 300  # 5 minutes
_DEFAULT_MAX_SIZE = 128

_cache: dict[str, tuple[str, float]] = {}  # key → (result, expires_at)

# Pure, idempotent built-in tools whose results are safe to cache within a TTL.
# Excludes memory tools (mutate/read state), load_skill, and dynamic MCP tools.
CACHEABLE_TOOLS: frozenset[str] = frozenset(
    {
        "web_search",
        "fetch_url",
        "fetch_url_batch",
        "fetch_url_page",
        "extract_structured_data",
        "list_dir_tree",
        "glob_files",
        "grep_code",
        "view_file_content",
        "compare_knowledge_bases",
        "verify_knowledge_base_json",
        "check_section_depth",
        "check_feature_depth",
        "format_markdown_reference",
    }
)


def is_cacheable(tool_name: str) -> bool:
    """Return True if a tool's result is safe to cache within the TTL window."""
    return tool_name in CACHEABLE_TOOLS


def _make_key(tool_name: str, kwargs: dict[str, Any]) -> str:
    payload = json.dumps({"tool": tool_name, "args": kwargs}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def cache_get(tool_name: str, kwargs: dict[str, Any]) -> str | None:
    key = _make_key(tool_name, kwargs)
    entry = _cache.get(key)
    if entry is None:
        return None
    result, expires_at = entry
    if time.monotonic() > expires_at:
        del _cache[key]
        return None
    logger.debug("[tool_cache] HIT for tool '{}' key={}", tool_name, key[:8])
    return result


def cache_set(
    tool_name: str, kwargs: dict[str, Any], result: str, ttl: float = _DEFAULT_TTL
) -> None:
    if len(_cache) >= _DEFAULT_MAX_SIZE:
        # Evict expired entries first, then oldest
        now = time.monotonic()
        expired = [k for k, (_, exp) in _cache.items() if now > exp]
        for k in expired:
            del _cache[k]
        if len(_cache) >= _DEFAULT_MAX_SIZE:
            oldest = next(iter(_cache))
            del _cache[oldest]

    key = _make_key(tool_name, kwargs)
    _cache[key] = (result, time.monotonic() + ttl)
    logger.debug("[tool_cache] SET for tool '{}' key={} ttl={}s", tool_name, key[:8], ttl)


def cache_stats() -> dict[str, int]:
    now = time.monotonic()
    active = sum(1 for _, (_, exp) in _cache.items() if now <= exp)
    return {"total": len(_cache), "active": active, "expired": len(_cache) - active}
