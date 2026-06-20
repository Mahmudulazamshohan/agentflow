"""Writer tools — validate, enrich, and quality-check knowledge base output."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.tools import tool
from loguru import logger

from src.models import REQUIRED_SECTIONS
from src.tools.registry import register_tool

_MIN_SECTION_WORDS = {
    "Overview": 150,
    "Key Concepts": 200,
    "Examples": 120,
    "Best Practices": 150,
    "References": 10,
    "Summary": 80,
}


@tool("verify_knowledge_base_json")
def verify_knowledge_base_json(json_str: str | dict[str, Any]) -> str:
    """Validate a JSON string or dictionary against the KnowledgeBase schema.

    Checks structure, required sections in order, minimum word counts,
    and required semantic tags (<glossary>, <best-practice>, <gotcha>).

    Args:
        json_str: The JSON string or dictionary to validate.

    Returns:
        VALID message or specific error details to fix.
    """
    if isinstance(json_str, dict):
        data = json_str
    else:
        text = re.sub(r"<think>.*?</think>", "", json_str, flags=re.DOTALL).strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        json_match = re.search(r"\{[\s\S]*\}", text)
        if json_match:
            text = json_match.group(0)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            return f"Error: Invalid JSON. {exc}"

    if not isinstance(data, dict):
        return "Error: JSON root must be a dictionary."
    if "title" not in data:
        return "Error: Missing required field 'title'."
    if "sections" not in data:
        return "Error: Missing required field 'sections'."

    sections = data["sections"]
    if not isinstance(sections, list):
        return "Error: 'sections' must be a list."

    actual_titles = []
    issues: list[str] = []

    for idx, s in enumerate(sections):
        if not isinstance(s, dict):
            return f"Error: Section {idx} is not a dict."
        if "title" not in s or "content" not in s:
            return f"Error: Section {idx} missing 'title' or 'content'."
        actual_titles.append(s["title"])

    if actual_titles != REQUIRED_SECTIONS:
        return (
            f"Error: Sections must be exactly {REQUIRED_SECTIONS} in order.\n"
            f"Got: {actual_titles}"
        )

    # Per-section quality checks
    for s in sections:
        title = s["title"]
        content = s.get("content", "")
        word_count = len(content.split())
        min_words = _MIN_SECTION_WORDS.get(title, 50)

        if word_count < min_words:
            issues.append(
                f"Section '{title}': only {word_count} words "
                f"(minimum {min_words}). Expand with more detail."
            )

        if title == "Key Concepts" and "<glossary>" not in content:
            issues.append(
                "Section 'Key Concepts': missing <glossary> block. "
                "Wrap terminology definitions in <glossary>...</glossary>."
            )

        if title == "Best Practices":
            if "<best-practice" not in content:
                issues.append(
                    "Section 'Best Practices': missing <best-practice id=\"...\"> tags. "
                    "Wrap each recommendation."
                )
            if "<gotcha" not in content:
                issues.append(
                    "Section 'Best Practices': missing <gotcha id=\"...\"> tags. "
                    "Wrap each pitfall/warning."
                )

        if title == "Examples" and "```" not in content:
            issues.append(
                "Section 'Examples': no code blocks found. "
                "Add fenced code blocks with language tags."
            )

        if title == "References":
            urls = re.findall(r"https?://\S+", content)
            if len(urls) < 3:
                issues.append(
                    f"Section 'References': only {len(urls)} URL(s) found. "
                    "Include at least 3 authoritative links."
                )

    if issues:
        return "ISSUES FOUND — fix before outputting:\n" + "\n".join(f"- {i}" for i in issues)

    return "VALID: JSON structure and content quality conform to the KnowledgeBase schema."


@tool("check_section_depth")
def check_section_depth(section_title: str, content: str) -> str:
    """Check whether a single KB section meets depth and formatting requirements.

    Use this on each section before assembling the final JSON to catch gaps early.

    Args:
        section_title: Exact section name (e.g. "Best Practices").
        content: The markdown content string for this section.

    Returns:
        PASS or a list of specific issues with how to fix them.
    """
    section_title = section_title.strip()
    logger.info(
        "[check_section_depth] section: {!r}, {} words",
        section_title,
        len(content.split()),
    )
    issues: list[str] = []
    word_count = len(content.split())
    min_words = _MIN_SECTION_WORDS.get(section_title, 50)

    if word_count < min_words:
        issues.append(
            f"Too short: {word_count} words, need ≥{min_words}. Add more technical detail."
        )

    if section_title == "Key Concepts":
        if "<glossary>" not in content:
            issues.append("Missing <glossary>...</glossary> block around terminology definitions.")
        terms = re.findall(r"\*\*(.+?)\*\*", content)
        if len(terms) < 4:
            issues.append(f"Only {len(terms)} bold terms found. Define at least 4 key terms.")

    if section_title == "Best Practices":
        bp_count = len(re.findall(r"<best-practice", content))
        gotcha_count = len(re.findall(r"<gotcha", content))
        if bp_count == 0:
            issues.append("No <best-practice id=\"...\"> tags. Wrap each recommendation.")
        elif bp_count < 3:
            issues.append(f"Only {bp_count} best-practice block(s). Add at least 3.")
        if gotcha_count == 0:
            issues.append("No <gotcha id=\"...\"> tags. Wrap each pitfall/warning.")

    if section_title == "Examples":
        code_blocks = re.findall(r"```\w*", content)
        if len(code_blocks) < 2:
            issues.append(
                f"Only {len(code_blocks)} code block(s). "
                "Include at least 2 complete examples."
            )
        path_annotations = content.count("// Path:")
        if path_annotations == 0:
            issues.append(
                "No '// Path:' annotations in code blocks. "
                "Add file path comments at top of each block."
            )

    if section_title == "References":
        urls = re.findall(r"https?://\S+", content)
        if len(urls) < 3:
            issues.append(f"Only {len(urls)} URLs. Add at least 3 authoritative references.")

    if not issues:
        return (
            f"PASS: '{section_title}' meets all depth and formatting requirements "
            f"({word_count} words)."
        )

    return f"ISSUES in '{section_title}':\n" + "\n".join(f"- {i}" for i in issues)


@tool("format_markdown_reference")
def format_markdown_reference(title: str, url: str, description: str = "") -> str:
    """Format a reference into a standard markdown list entry.

    Args:
        title: Title or name of the reference.
        url: The URL.
        description: Optional brief description.

    Returns:
        Formatted markdown reference string.
    """
    title = title.strip()
    url = url.strip()
    description = description.strip()
    if description:
        return f"- [{title}]({url}) — {description}"
    return f"- [{title}]({url})"


_MIN_FEATURE_WORDS = {
    "description": 100,
    "internals": 200,
    "configuration": 20,
    "examples": 80,
    "api_reference": 30,
    "best_practices": 60,
    "use_cases": 60,
    "related_features": 5,
}


@tool("check_feature_depth")
def check_feature_depth(feature_name: str, feature_json: str | dict[str, Any]) -> str:
    """Validate a single FeatureDoc JSON object for depth and required formatting.

    Call this on EACH feature before assembling the final KB JSON.
    Checks all 8 fields for minimum word counts and required structural elements.

    Args:
        feature_name: The feature name (for error messages).
        feature_json: JSON string or object of the feature object (all 8 fields).

    Returns:
        PASS or a list of specific issues with how to fix each one.
    """
    logger.info("[check_feature_depth] feature: {!r}", feature_name)

    if isinstance(feature_json, dict):
        data = feature_json
    else:
        try:
            data = json.loads(feature_json)
        except json.JSONDecodeError as exc:
            return f"Error: Invalid JSON for feature '{feature_name}': {exc}"

    issues: list[str] = []
    required_fields = list(_MIN_FEATURE_WORDS.keys())

    for field in required_fields:
        value = data.get(field, "")
        word_count = len(str(value).split()) if value else 0
        min_w = _MIN_FEATURE_WORDS[field]
        if word_count < min_w:
            detail = (
                "Empty — must be populated."
                if word_count == 0
                else "Expand with more technical detail."
            )
            issues.append(
                f"Field '{field}': {word_count} words (need ≥{min_w}). "
                f"{detail}"
            )

    # Structural checks
    examples = data.get("examples", "")
    if examples:
        if "// Path:" not in str(examples):
            issues.append(
                "Field 'examples': missing '// Path:' annotation. "
                "Add file path comment at top of each code block."
            )
        code_blocks = re.findall(r"```", str(examples))
        if len(code_blocks) < 4:  # 2 complete blocks = 4 fences (open+close)
            issues.append(
                "Field 'examples': need at least 2 complete code blocks "
                "(```open...```close). Add more examples."
            )

    best_practices = data.get("best_practices", "")
    if best_practices:
        bp_count = len(re.findall(r"<best-practice", str(best_practices)))
        gotcha_count = len(re.findall(r"<gotcha", str(best_practices)))
        if bp_count < 3:
            issues.append(
                f"Field 'best_practices': only {bp_count} <best-practice> tag(s). Need ≥3."
            )
        if gotcha_count < 2:
            issues.append(f"Field 'best_practices': only {gotcha_count} <gotcha> tag(s). Need ≥2.")

    use_cases = data.get("use_cases", "")
    if use_cases:
        numbered = re.findall(r"^\s*\d+\.", str(use_cases), re.MULTILINE)
        if len(numbered) < 3:
            issues.append(f"Field 'use_cases': only {len(numbered)} numbered use case(s). Need ≥3.")

    api_reference = data.get("api_reference", "")
    if api_reference and "```" not in str(api_reference):
        issues.append(
            "Field 'api_reference': no code block found. Format signatures in fenced code blocks."
        )

    if not issues:
        total_words = sum(len(str(data.get(f, "")).split()) for f in required_fields)
        return (
            f"PASS: Feature '{feature_name}' meets all depth requirements "
            f"({total_words} total words across all fields)."
        )

    return f"ISSUES in feature '{feature_name}':\n" + "\n".join(f"- {i}" for i in issues)


register_tool(verify_knowledge_base_json)
register_tool(check_section_depth)
register_tool(check_feature_depth)
register_tool(format_markdown_reference)
