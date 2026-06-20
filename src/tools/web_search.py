"""Web search and URL fetch tools — DuckDuckGo search + full page content extraction."""

from __future__ import annotations

import asyncio
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

from langchain_core.tools import tool
from loguru import logger

from src.tools.registry import register_tool

_executor = ThreadPoolExecutor(max_workers=8)
_SEARCH_TIMEOUT = 20.0
_FETCH_TIMEOUT = 15.0
_MAX_RESULTS = 15
_SNIPPET_LEN = 1200  # chars per result body — enough for real substance
_FETCH_MAX_CHARS = 8000  # max chars from a fetched page
_FETCH_CHUNK_SIZE = 8000  # chars per chunk for paginated fetch


def _to_plain(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    text = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", text)
    text = re.sub(r"^#+\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"-{3,}", "", text)
    return text.strip()


_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def _ddg_search(query: str) -> str:
    from ddgs import DDGS

    results: list[str] = []
    last_exc: Exception | None = None
    # DuckDuckGo rate-limits aggressively; retry with backoff before giving up.
    for attempt in range(3):
        try:
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=_MAX_RESULTS):
                    title = r.get("title", "")
                    href = r.get("href", "")
                    body = r.get("body", "")[:_SNIPPET_LEN]
                    results.append(f"**{title}**\nURL: {href}\n{body}")
            break
        except Exception as exc:  # noqa: BLE001 — retry any transient search failure
            last_exc = exc
            logger.warning("[web_search] attempt {} failed: {}", attempt + 1, exc)
            time.sleep(1.5 * (attempt + 1))

    if not results:
        if last_exc is not None:
            return f"Search error after retries for {query!r}: {last_exc}"
        return f"No search results found for: {query}"

    return "\n\n---\n\n".join(results)


class _TextExtractor(HTMLParser):
    """Strip non-content tags and collect readable text chunks from HTML."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_tags = {"script", "style", "nav", "footer", "header", "noscript"}
        self._skip = 0
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: object) -> None:
        if tag.lower() in self._skip_tags:
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._skip_tags and self._skip > 0:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip == 0:
            stripped = data.strip()
            if stripped:
                self.chunks.append(stripped)


def _get_page_text(url: str) -> str:
    """Fetch a URL and return its full readable text (collapsed blank lines).

    Returns a ``[Non-text content type: ...]`` marker for non-HTML responses.
    """
    import httpx

    with httpx.Client(timeout=_FETCH_TIMEOUT, follow_redirects=True) as client:
        resp = client.get(url, headers=_BROWSER_HEADERS)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            return f"[Non-text content type: {content_type}]"
        parser = _TextExtractor()
        parser.feed(resp.text)
        text = "\n".join(parser.chunks)
        return re.sub(r"\n{3,}", "\n\n", text)


def _fetch_url_sync(url: str) -> str:
    """Fetch URL and return readable text truncated to ``_FETCH_MAX_CHARS``."""
    return _get_page_text(url)[:_FETCH_MAX_CHARS]


@tool("web_search")
async def web_search(query: str) -> str:
    """Search the internet for current technical information.

    Returns up to 15 results with title, URL, and a 1200-character snippet each.
    Use fetch_url to get the full content of any result URL.

    Args:
        query: The search query.

    Returns:
        Search results with titles, URLs, and substantive snippets.
    """
    logger.info("[web_search] query: {!r}", query)
    loop = asyncio.get_event_loop()
    try:
        result = await asyncio.wait_for(
            loop.run_in_executor(_executor, _ddg_search, query),
            timeout=_SEARCH_TIMEOUT,
        )
        logger.info("[web_search] got {} chars for query {!r}", len(result), query)
        return result
    except TimeoutError:
        logger.warning("[web_search] timed out for query: {!r}", query)
        return f"Search timed out for: {query}"
    except Exception as exc:
        logger.error("[web_search] error for query {!r}: {}", query, exc)
        return f"Search error: {exc}"


@tool("fetch_url")
async def fetch_url(url: str) -> str:
    """Fetch the full readable text content of a web page.

    Use this after web_search when a snippet isn't enough — fetch official docs,
    blog posts, RFCs, or GitHub READMEs to extract complete technical details,
    configuration examples, API signatures, or code samples.

    Args:
        url: The full URL to fetch (must start with http:// or https://).

    Returns:
        Up to 8000 characters of extracted readable text from the page.
    """
    if not url.startswith(("http://", "https://")):
        return f"Invalid URL (must start with http:// or https://): {url}"

    logger.info("[fetch_url] fetching: {!r}", url)
    loop = asyncio.get_event_loop()
    try:
        content = await asyncio.wait_for(
            loop.run_in_executor(_executor, _fetch_url_sync, url),
            timeout=_FETCH_TIMEOUT + 5,
        )
        logger.info("[fetch_url] fetched {} chars from {!r}", len(content), url)
        return content
    except TimeoutError:
        logger.warning("[fetch_url] timed out for url: {!r}", url)
        return f"Fetch timed out for: {url}"
    except Exception as exc:
        logger.error("[fetch_url] error for url {!r}: {}", url, exc)
        return f"Fetch error: {exc}"


@tool("fetch_url_batch")
async def fetch_url_batch(urls: list[str]) -> str:
    """Fetch multiple URLs in parallel and return all their text content.

    More efficient than calling fetch_url repeatedly. Use when you have several
    URLs from search results that you want to retrieve simultaneously.

    Args:
        urls: List of URLs to fetch (each must start with http:// or https://).

    Returns:
        Each URL's content separated by dividers, or error messages for failures.
    """
    if not urls:
        return "No URLs provided."

    logger.info("[fetch_url_batch] fetching {} URLs in parallel", len(urls))

    async def _fetch_one(url: str) -> str:
        if not url.startswith(("http://", "https://")):
            return f"[{url}]\nInvalid URL (must start with http:// or https://)"
        loop = asyncio.get_event_loop()
        try:
            content = await asyncio.wait_for(
                loop.run_in_executor(_executor, _fetch_url_sync, url),
                timeout=_FETCH_TIMEOUT + 5,
            )
            return f"[{url}]\n{content}"
        except TimeoutError:
            return f"[{url}]\nFetch timed out."
        except Exception as exc:
            return f"[{url}]\nFetch error: {exc}"

    results = await asyncio.gather(*[_fetch_one(url) for url in urls])
    return "\n\n" + "=" * 60 + "\n\n".join(results)


@tool("fetch_url_page")
async def fetch_url_page(url: str, page: int = 0) -> str:
    """Fetch a specific page (chunk) of a long web document.

    Use when fetch_url truncates — fetch page 0 first, then page 1, 2, etc.
    Each page returns up to 8000 characters. Check 'Total pages' in the response.

    Args:
        url: The full URL to fetch (must start with http:// or https://).
        page: Zero-indexed page number (default 0 = first 8000 chars).

    Returns:
        The requested chunk with page info header, or an error message.
    """
    if not url.startswith(("http://", "https://")):
        return f"Invalid URL (must start with http:// or https://): {url}"

    logger.info("[fetch_url_page] fetching page {} of: {!r}", page, url)

    loop = asyncio.get_event_loop()
    try:
        full_text = await asyncio.wait_for(
            loop.run_in_executor(_executor, _get_page_text, url),
            timeout=_FETCH_TIMEOUT + 5,
        )
    except TimeoutError:
        return f"Fetch timed out for: {url}"
    except Exception as exc:
        return f"Fetch error: {exc}"

    total_pages = max(1, (len(full_text) + _FETCH_CHUNK_SIZE - 1) // _FETCH_CHUNK_SIZE)
    page = max(0, min(page, total_pages - 1))
    start = page * _FETCH_CHUNK_SIZE
    chunk = full_text[start : start + _FETCH_CHUNK_SIZE]

    header = f"[Page {page + 1}/{total_pages} | {len(full_text)} total chars | URL: {url}]\n\n"
    return header + chunk


register_tool(web_search)
register_tool(fetch_url)
register_tool(fetch_url_batch)
register_tool(fetch_url_page)
