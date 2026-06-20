"""Tests for the TTL tool-result cache and its allowlist."""

from __future__ import annotations

import time

import src.tools.cache as cache_mod
from src.tools.cache import (
    cache_get,
    cache_set,
    cache_stats,
    is_cacheable,
)


def _clear_cache() -> None:
    cache_mod._cache.clear()


def test_is_cacheable_allowlist() -> None:
    assert is_cacheable("web_search") is True
    assert is_cacheable("fetch_url") is True
    assert is_cacheable("grep_code") is True
    # Not pure / not built-in → never cached
    assert is_cacheable("remember_fact") is False
    assert is_cacheable("load_skill") is False
    assert is_cacheable("some_mcp_tool") is False


def test_cache_set_and_get_round_trip() -> None:
    _clear_cache()
    cache_set("web_search", {"query": "asyncio"}, "RESULT")
    assert cache_get("web_search", {"query": "asyncio"}) == "RESULT"


def test_cache_miss_on_different_args() -> None:
    _clear_cache()
    cache_set("web_search", {"query": "asyncio"}, "RESULT")
    assert cache_get("web_search", {"query": "threads"}) is None


def test_cache_respects_ttl() -> None:
    _clear_cache()
    cache_set("fetch_url", {"url": "http://x"}, "BODY", ttl=0.05)
    assert cache_get("fetch_url", {"url": "http://x"}) == "BODY"
    time.sleep(0.06)
    assert cache_get("fetch_url", {"url": "http://x"}) is None


def test_cache_evicts_when_full() -> None:
    _clear_cache()
    for i in range(cache_mod._DEFAULT_MAX_SIZE + 10):
        cache_set("grep_code", {"query": f"q{i}"}, f"r{i}")
    assert len(cache_mod._cache) <= cache_mod._DEFAULT_MAX_SIZE


def test_cache_stats_reports_active_and_expired() -> None:
    _clear_cache()
    cache_set("web_search", {"query": "a"}, "ra", ttl=100)
    cache_set("web_search", {"query": "b"}, "rb", ttl=0.01)
    time.sleep(0.02)
    stats = cache_stats()
    assert stats["total"] == 2
    assert stats["active"] == 1
    assert stats["expired"] == 1
