"""Tests for writer tools."""

from __future__ import annotations

import json

from src.models import REQUIRED_SECTIONS
from src.tools.writer_tools import (
    check_feature_depth,
    check_section_depth,
    format_markdown_reference,
    verify_knowledge_base_json,
)

# Minimal content strings that satisfy word-count thresholds per section
_SECTION_CONTENT = {
    "Overview": " ".join(["word"] * 160),
    "Key Concepts": (
        " ".join(["word"] * 210)
        + "\n<glossary>\n"
        "- **Term**: definition\n"
        "- **Another**: def\n"
        "- **Third**: def\n"
        "- **Fourth**: def\n"
        "</glossary>"
    ),
    "Examples": (
        " ".join(["word"] * 130)
        + "\n```python\n# Path: example.py\n# Purpose: demo\nprint('hello')\n```\n"
        + "```bash\n# Path: shell\n# Purpose: run\necho hi\n```"
    ),
    "Best Practices": (
        " ".join(["word"] * 160)
        + '\n<best-practice id="bp-1">Use X</best-practice>'
        + '\n<best-practice id="bp-2">Use Y</best-practice>'
        + '\n<best-practice id="bp-3">Use Z</best-practice>'
        + '\n<gotcha id="gotcha-1">Avoid A</gotcha>'
    ),
    "References": (
        "- [Docs](https://example.com) — Official docs\n"
        "- [RFC](https://rfc.example.com) — RFC\n"
        "- [Blog](https://blog.example.com) — Post"
    ),
    "Summary": " ".join(["word"] * 90),
}


def _valid_json() -> dict:
    return {
        "title": "Asyncio in Python",
        "sections": [{"title": s, "content": _SECTION_CONTENT[s]} for s in REQUIRED_SECTIONS],
    }


def test_verify_knowledge_base_json_valid() -> None:
    result = verify_knowledge_base_json.invoke({"json_str": json.dumps(_valid_json())})
    assert "VALID" in result


def test_verify_knowledge_base_json_dict_input() -> None:
    result = verify_knowledge_base_json.invoke({"json_str": _valid_json()})
    assert "VALID" in result


def test_verify_knowledge_base_json_invalid_json() -> None:
    result = verify_knowledge_base_json.invoke({"json_str": '{"title": "Asyncio", "sections": ['})
    assert "Error: Invalid JSON" in result


def test_verify_knowledge_base_json_missing_fields() -> None:
    result = verify_knowledge_base_json.invoke({"json_str": json.dumps({"title": "Asyncio"})})
    assert "Missing required field 'sections'" in result


def test_verify_knowledge_base_json_wrong_sections() -> None:
    invalid_data = {
        "title": "Asyncio",
        "sections": [
            {"title": "Overview", "content": "Overview content"},
            {"title": "Summary", "content": "Summary content"},
        ],
    }
    result = verify_knowledge_base_json.invoke({"json_str": json.dumps(invalid_data)})
    assert "Error: Sections must be exactly" in result


def test_check_section_depth_pass() -> None:
    result = check_section_depth.invoke(
        {"section_title": "Overview", "content": _SECTION_CONTENT["Overview"]}
    )
    assert "PASS" in result


def test_check_section_depth_too_short() -> None:
    result = check_section_depth.invoke(
        {"section_title": "Overview", "content": "Too short."}
    )
    assert "Too short" in result


def test_check_section_depth_strips_title_whitespace() -> None:
    result = check_section_depth.invoke(
        {"section_title": "Examples  ", "content": " ".join(["word"] * 130)}
    )
    assert "code block" in result


def test_check_section_depth_key_concepts_missing_glossary() -> None:
    content = (
        " ".join(["word"] * 210)
        + "\n**Term**: definition\n"
        "**Another**: def\n"
        "**Third**: def\n"
        "**Fourth**: def"
    )
    result = check_section_depth.invoke({"section_title": "Key Concepts", "content": content})
    assert "glossary" in result.lower()


def test_check_section_depth_best_practices_missing_tags() -> None:
    content = " ".join(["word"] * 160) + "\nUse this approach.\nAvoid that approach."
    result = check_section_depth.invoke({"section_title": "Best Practices", "content": content})
    assert "best-practice" in result


def test_format_markdown_reference_with_desc() -> None:
    result = format_markdown_reference.invoke(
        {
            "title": "Python Docs",
            "url": "https://python.org",
            "description": "Official Python website",
        }
    )
    assert result == "- [Python Docs](https://python.org) — Official Python website"


def test_format_markdown_reference_without_desc() -> None:
    result = format_markdown_reference.invoke({"title": "Python Docs", "url": "https://python.org"})
    assert result == "- [Python Docs](https://python.org)"


def test_check_feature_depth_accepts_dict_input() -> None:
    feature = {
        "description": " ".join(["description"] * 110),
        "internals": " ".join(["internals"] * 210),
        "configuration": " ".join(["configuration"] * 25),
        "examples": (
            " ".join(["example"] * 90)
            + "\n```python\n"
            "// Path: examples/basic.py\n"
            "// Purpose: basic example\n"
            "print('a')\n"
            "```\n"
            "```python\n"
            "// Path: examples/advanced.py\n"
            "// Purpose: advanced example\n"
            "print('b')\n"
            "```"
        ),
        "api_reference": " ".join(["api"] * 35) + "\n```python\ndef run() -> None: ...\n```",
        "best_practices": (
            " ".join(["practice"] * 70)
            + '\n<best-practice id="bp-1">Use one.</best-practice>'
            + '\n<best-practice id="bp-2">Use two.</best-practice>'
            + '\n<best-practice id="bp-3">Use three.</best-practice>'
            + '\n<gotcha id="g-1">Avoid one.</gotcha>'
            + '\n<gotcha id="g-2">Avoid two.</gotcha>'
        ),
        "use_cases": (
            "1. " + " ".join(["case"] * 20)
            + "\n2. " + " ".join(["case"] * 20)
            + "\n3. " + " ".join(["case"] * 20)
        ),
        "related_features": "MLA relates to sparse attention and KV cache compression.",
    }

    result = check_feature_depth.invoke(
        {"feature_name": "Multi-Head Latent Attention", "feature_json": feature}
    )
    assert "PASS" in result
