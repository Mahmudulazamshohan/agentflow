"""Critic tools — KB comparison and tool introspection."""

from __future__ import annotations

import json
import re

from langchain_core.tools import tool
from loguru import logger

from src.tools.registry import TOOL_REGISTRY, register_tool


@tool("compare_knowledge_bases")
def compare_knowledge_bases(current_kb_json: str, reference_kb_json: str) -> str:
    """Compare two knowledge base JSON documents and report structural and content differences.

    Use when you want to evaluate the current KB against a prior version or a reference
    standard. Reports: section presence, word count changes, missing required semantic tags,
    and reference count differences.

    Args:
        current_kb_json: The KB being evaluated (JSON string or raw dict string).
        reference_kb_json: The KB to compare against (JSON string or raw dict string).

    Returns:
        A structured diff report as plain text.
    """
    logger.info("[compare_knowledge_bases] comparing KBs")

    def _parse(s: str) -> dict | None:
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            # Try extracting JSON from markdown code fence
            m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(1))
                except json.JSONDecodeError:
                    pass
            return None

    current = _parse(current_kb_json)
    reference = _parse(reference_kb_json)

    if current is None:
        return "ERROR: Could not parse current_kb_json as JSON."
    if reference is None:
        return "ERROR: Could not parse reference_kb_json as JSON."

    lines: list[str] = ["=== Knowledge Base Comparison ===\n"]

    # Title comparison
    cur_title = current.get("title", "(no title)")
    ref_title = reference.get("title", "(no title)")
    lines.append(f"Current title : {cur_title}")
    lines.append(f"Reference title: {ref_title}\n")

    # Section-level comparison
    cur_sections: dict[str, str] = {
        s["title"]: s.get("content", "") for s in current.get("sections", []) if isinstance(s, dict)
    }
    ref_sections: dict[str, str] = {
        s["title"]: s.get("content", "") for s in reference.get("sections", []) if isinstance(s, dict)
    }

    all_titles = sorted(set(cur_sections) | set(ref_sections))
    lines.append("--- Section Comparison ---")
    for title in all_titles:
        in_cur = title in cur_sections
        in_ref = title in ref_sections
        if in_cur and in_ref:
            cur_words = len(cur_sections[title].split())
            ref_words = len(ref_sections[title].split())
            delta = cur_words - ref_words
            sign = "+" if delta >= 0 else ""
            lines.append(f"  [BOTH] {title}: {cur_words} words (ref: {ref_words}, {sign}{delta})")
        elif in_cur:
            cur_words = len(cur_sections[title].split())
            lines.append(f"  [ADDED] {title}: {cur_words} words (not in reference)")
        else:
            ref_words = len(ref_sections[title].split())
            lines.append(f"  [MISSING] {title}: present in reference ({ref_words} words) but not in current")

    # Semantic tag check
    required_tags = ["<glossary>", "<best-practice>", "<gotcha>"]
    lines.append("\n--- Semantic Tags in Current KB ---")
    cur_full_text = " ".join(cur_sections.values())
    for tag in required_tags:
        count = cur_full_text.count(tag)
        status = "OK" if count > 0 else "MISSING"
        lines.append(f"  [{status}] {tag}: {count} occurrence(s)")

    # Reference URL count
    ref_section_text = cur_sections.get("References", "")
    url_count = len(re.findall(r"https?://\S+", ref_section_text))
    ref_url_count = len(re.findall(r"https?://\S+", ref_sections.get("References", "")))
    lines.append("\n--- References ---")
    lines.append(f"  Current URLs : {url_count}")
    lines.append(f"  Reference URLs: {ref_url_count}")

    # Feature docs
    cur_features = len(current.get("features", []))
    ref_features = len(reference.get("features", []))
    lines.append("\n--- Feature Docs ---")
    lines.append(f"  Current : {cur_features}")
    lines.append(f"  Reference: {ref_features}")

    return "\n".join(lines)


@tool("list_tools")
def list_tools() -> str:
    """List all tools currently available in this agent's registry.

    Use to discover what tools you have access to before deciding which to call.
    Returns tool names and one-line descriptions.

    Returns:
        Newline-separated list of available tool names and their descriptions.
    """
    logger.info("[list_tools] listing {} registered tools", len(TOOL_REGISTRY))
    lines = [f"Available tools ({len(TOOL_REGISTRY)} total):\n"]
    for name, t in sorted(TOOL_REGISTRY.items()):
        desc = (t.description or "").strip().splitlines()[0][:120] if t.description else "(no description)"
        lines.append(f"  {name}: {desc}")
    return "\n".join(lines)


register_tool(compare_knowledge_bases)
register_tool(list_tools)
