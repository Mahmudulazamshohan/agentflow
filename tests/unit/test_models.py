"""Tests for Pydantic message contracts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models import (
    REQUIRED_SECTIONS,
    AgentMessage,
    KnowledgeBase,
    KnowledgeSection,
)


def make_sections() -> list[KnowledgeSection]:
    return [KnowledgeSection(title=t, content=f"Content for {t}") for t in REQUIRED_SECTIONS]


def test_agent_message_happy() -> None:
    msg = AgentMessage(sender="researcher", recipient="synthesizer", payload={"notes": "x"})
    assert msg.sender == "researcher"
    assert msg.timestamp is not None


def test_knowledge_base_valid_sections() -> None:
    kb = KnowledgeBase(
        topic="Python asyncio", title="Python asyncio Guide", sections=make_sections()
    )
    assert len(kb.sections) == 6


def test_knowledge_base_wrong_section_order() -> None:
    sections = list(reversed(make_sections()))
    with pytest.raises(ValidationError, match="Sections must be exactly"):
        KnowledgeBase(topic="t", title="t", sections=sections)


def test_knowledge_base_missing_section() -> None:
    sections = make_sections()[:-1]  # drop Summary
    with pytest.raises(ValidationError):
        KnowledgeBase(topic="t", title="t", sections=sections)


def test_to_markdown_has_frontmatter_and_sections() -> None:
    kb = KnowledgeBase(
        topic="asyncio",
        title="Asyncio Guide",
        sections=make_sections(),
        model="qwen3:27b",
        metadata={"category": "Concurrency", "dependencies": ["asyncio"]},
    )
    md = kb.to_markdown()
    assert "---" in md
    assert "title: Asyncio Guide" in md
    assert "## Overview: Asyncio Guide" in md
    assert "## Summary: Asyncio Guide" in md
    assert "<metadata>" in md
    assert '"headline": "Asyncio Guide"' in md
    assert '"subject": "asyncio"' in md
    assert '"category": "Concurrency"' in md
    assert '"dependencies": [\n    "asyncio"\n  ]' in md
