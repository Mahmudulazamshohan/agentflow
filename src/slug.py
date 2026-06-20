"""Slug generation utilities for KB output directory naming."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlparse

_STOP_WORDS = frozenset(
    "a an the and or but in on at to for of with by from is are was were be been"
    " this that these those it its".split()
)
_MAX_SLUG_LEN = 60


def _extract_meaningful_text(text: str) -> tuple[str, bool]:
    """Return (text, is_url_derived). URL-derived text skips stop-word pruning."""
    stripped = text.strip()
    try:
        parsed = urlparse(stripped)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            path = parsed.path.rstrip("/")
            segments = [re.sub(r"\.[a-z]{2,5}$", "", s) for s in path.split("/") if len(s) > 1]
            segments = [s for s in segments if s]
            if segments:
                return segments[-1].replace("-", " ").replace("_", " "), True
            return parsed.netloc.split(".")[0], True
    except Exception:
        pass
    return stripped, False


def slugify(text: str) -> str:
    """Lowercase kebab-case ASCII slug with stop-word pruning and URL awareness."""
    meaningful, is_url = _extract_meaningful_text(text)
    normalized = unicodedata.normalize("NFKD", meaningful)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    ascii_text = re.sub(r"[^a-z0-9\s-]", " ", ascii_text)
    words = ascii_text.split()
    if not is_url:
        words = [w for w in words if w not in _STOP_WORDS] or words
    slug = re.sub(r"-{2,}", "-", "-".join(words)).strip("-")
    if len(slug) > _MAX_SLUG_LEN:
        slug = slug[:_MAX_SLUG_LEN].rsplit("-", 1)[0]
    return slug or "topic"
