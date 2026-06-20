"""Structured data extraction tool — pull tables, code, headers, links from web pages."""

from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from langchain_core.tools import tool
from loguru import logger

from src.tools.registry import register_tool

_executor = ThreadPoolExecutor(max_workers=4)
_FETCH_TIMEOUT = 20.0

ExtractType = Literal["tables", "code", "headers", "links", "metadata"]


def _extract_sync(url: str, extract: list[str]) -> dict[str, object]:
    import httpx

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }
    with httpx.Client(timeout=_FETCH_TIMEOUT, follow_redirects=True) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            return {"error": f"Non-text content type: {content_type}"}
        html = resp.text

    result: dict[str, object] = {"url": url}

    try:
        from selectolax.parser import HTMLParser as SParser
        tree = SParser(html)
    except ImportError:
        return {"error": "selectolax not installed — run: pip install selectolax"}

    if "tables" in extract:
        tables: list[list[list[str]]] = []
        for table in tree.css("table"):
            rows = []
            for row in table.css("tr"):
                cells = [cell.text(strip=True) for cell in row.css("td,th")]
                if any(cells):
                    rows.append(cells)
            if rows:
                tables.append(rows)
        result["tables"] = tables

    if "code" in extract:
        code_blocks = []
        for node in tree.css("pre,code"):
            text = node.text(strip=True)
            if text and len(text) > 10:
                code_blocks.append(text[:2000])
        result["code"] = code_blocks

    if "headers" in extract:
        headings: list[dict[str, str]] = []
        for tag in ("h1", "h2", "h3", "h4"):
            for node in tree.css(tag):
                text = node.text(strip=True)
                if text:
                    headings.append({"level": tag, "text": text})
        result["headers"] = headings

    if "links" in extract:
        links: list[dict[str, str]] = []
        for node in tree.css("a[href]"):
            href = node.attributes.get("href", "")
            text = node.text(strip=True)
            if href and (href.startswith("http") or href.startswith("/")):
                links.append({"href": href, "text": text})
        result["links"] = links[:100]

    if "metadata" in extract:
        meta: dict[str, str] = {}
        title_node = tree.css_first("title")
        if title_node:
            meta["title"] = title_node.text(strip=True)
        for node in tree.css("meta[name],meta[property]"):
            name = node.attributes.get("name") or node.attributes.get("property", "")
            content = node.attributes.get("content", "")
            if name and content:
                meta[name] = content
        result["metadata"] = meta

    return result


@tool("extract_structured_data")
async def extract_structured_data(
    url: str,
    extract: list[str],
) -> str:
    """Extract structured elements (tables, code, headers, links, metadata) from a web page.

    More precise than fetch_url — returns structured JSON instead of raw text.
    Useful for API docs (grab code blocks), specs (grab tables), or pages with
    structured content that raw text extraction would mangle.

    Args:
        url: The full URL to fetch (must start with http:// or https://).
        extract: List of element types to extract. Options:
            - "tables": HTML tables as list of rows
            - "code": <pre>/<code> blocks
            - "headers": h1-h4 headings with levels
            - "links": anchor links with href and text
            - "metadata": <title> and <meta> tags

    Returns:
        JSON string with extracted elements keyed by type.
    """
    if not url.startswith(("http://", "https://")):
        return f"Invalid URL (must start with http:// or https://): {url}"

    valid_types = {"tables", "code", "headers", "links", "metadata"}
    invalid = [e for e in extract if e not in valid_types]
    if invalid:
        return f"Invalid extract types: {invalid}. Valid: {sorted(valid_types)}"

    logger.info("[extract_structured_data] url={!r} extract={}", url, extract)
    loop = asyncio.get_event_loop()
    try:
        data = await asyncio.wait_for(
            loop.run_in_executor(_executor, _extract_sync, url, extract),
            timeout=_FETCH_TIMEOUT + 5,
        )
        return json.dumps(data, ensure_ascii=False, indent=2)
    except TimeoutError:
        return f"Extraction timed out for: {url}"
    except Exception as exc:
        logger.error("[extract_structured_data] error for {!r}: {}", url, exc)
        return f"Extraction error: {exc}"


register_tool(extract_structured_data)
