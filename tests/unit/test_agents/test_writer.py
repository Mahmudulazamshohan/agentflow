"""Unit tests for Writer agent — tasks 6.7."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from src.agents.base import AgentContext, _build_run_log_dir_name
from src.agents.writer import Writer
from src.config import SwarmConfig
from src.memory.provider import get_memory_store, reset_memory_store
from src.models import REQUIRED_SECTIONS, KnowledgeBase, ResearchNotes


def _writer_json(topic: str = "Python asyncio") -> str:
    return json.dumps(
        {
            "title": f"{topic} Guide",
            "sections": [
                {"title": t, "content": f"Content for {t} section."} for t in REQUIRED_SECTIONS
            ],
        }
    )


def test_run_log_dir_name_is_human_readable() -> None:
    name = _build_run_log_dir_name(
        run_id="96eb5095f0d5",
        topic="analysis https://bullmq.io/",
        model_name="gemma4:12b",
        now=datetime(2026, 6, 15, 0, 21, tzinfo=UTC),
    )

    assert name == "2026-06-15_0021_analysis-https-bullmq-io_gemma4-12b_96eb5095f0d5"


@pytest.mark.asyncio
async def test_writer_returns_knowledge_base(make_llm, cfg: SwarmConfig) -> None:
    llm = make_llm([_writer_json("Python asyncio")])
    notes = ResearchNotes(topic="Python asyncio", content="Research notes content.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python asyncio", research_notes=notes)
    output = await agent.run(ctx)
    kb: KnowledgeBase = output["knowledge_base"]
    assert isinstance(kb, KnowledgeBase)
    assert kb.topic == "Python asyncio"
    assert len(kb.sections) == 6


@pytest.mark.asyncio
async def test_writer_section_titles_match_required(make_llm, cfg: SwarmConfig) -> None:
    llm = make_llm([_writer_json("Python asyncio")])
    notes = ResearchNotes(topic="Python asyncio", content="Draft.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python asyncio", research_notes=notes)
    output = await agent.run(ctx)
    titles = [s.title for s in output["knowledge_base"].sections]
    assert titles == REQUIRED_SECTIONS


@pytest.mark.asyncio
async def test_writer_to_markdown_has_frontmatter(make_llm, cfg: SwarmConfig) -> None:
    llm = make_llm([_writer_json("asyncio")])
    notes = ResearchNotes(topic="asyncio", content="Draft.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="asyncio", research_notes=notes)
    output = await agent.run(ctx)
    md = output["knowledge_base"].to_markdown()
    assert "---" in md
    assert "topic: asyncio" in md
    assert "## Overview" in md
    assert "## Summary" in md


@pytest.mark.asyncio
async def test_writer_strips_markdown_fences(make_llm, cfg: SwarmConfig) -> None:
    raw = "```json\n" + _writer_json("asyncio") + "\n```"
    llm = make_llm([raw])
    notes = ResearchNotes(topic="asyncio", content="Draft.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="asyncio", research_notes=notes)
    output = await agent.run(ctx)
    assert isinstance(output["knowledge_base"], KnowledgeBase)


@pytest.mark.asyncio
async def test_writer_fallback_markdown_parser(make_llm, cfg: SwarmConfig) -> None:
    raw_markdown = (
        "# Custom Title\n\n"
        "## 1. Core Architecture\n"
        "Starlette and Pydantic details.\n\n"
        "## 2. Examples\n"
        "```python\n"
        "import fastapi\n"
        "```\n\n"
        "## 3. Best Practices\n"
        "Do not block the event loop.\n"
    )
    llm = make_llm([raw_markdown])
    notes = ResearchNotes(topic="FastAPI", content="Draft.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="FastAPI", research_notes=notes)
    output = await agent.run(ctx)
    kb: KnowledgeBase = output["knowledge_base"]
    assert isinstance(kb, KnowledgeBase)
    assert kb.title == "Custom Title"
    assert kb.topic == "FastAPI"
    assert len(kb.sections) == 6
    assert kb.sections[0].title == "Overview"
    assert "Starlette and Pydantic details" in kb.sections[0].content
    assert kb.sections[2].title == "Examples"
    assert "import fastapi" in kb.sections[2].content


@pytest.mark.asyncio
async def test_writer_fallback_preserves_feature_references_from_research_sections(
    make_llm, cfg: SwarmConfig
) -> None:
    raw_markdown = "not valid json"
    notes = ResearchNotes(
        topic="BullMQ",
        content="Research notes.",
        sections={
            "feature:Job Lifecycle & State Machine": (
                "**Description**: Jobs move through waiting, active, completed, and failed states."
            )
        },
    )
    agent = Writer(llm=make_llm([raw_markdown]), config=cfg)
    output = await agent.run(AgentContext(topic="BullMQ", research_notes=notes))
    kb: KnowledgeBase = output["knowledge_base"]

    assert len(kb.features) == 1
    assert kb.features[0].name == "Job Lifecycle & State Machine"
    assert "waiting, active" in kb.features[0].description


@pytest.mark.asyncio
async def test_writer_fallback_extracts_features_from_raw_research_when_sections_missing(
    make_llm, cfg: SwarmConfig
) -> None:
    raw_markdown = "not valid json"
    notes = ResearchNotes(
        topic="BullMQ",
        content=(
            "### Feature Summaries\n\n"
            "#### Feature: Redis Connection Management\n"
            "Connection pooling and persistence details.\n\n"
            "#### Feature: Flow (DAG Support)\n"
            "Parent and child job graph details.\n\n"
            "### References\n"
            "- https://docs.bullmq.io/\n"
        ),
    )
    agent = Writer(llm=make_llm([raw_markdown]), config=cfg)
    output = await agent.run(AgentContext(topic="BullMQ", research_notes=notes))
    kb: KnowledgeBase = output["knowledge_base"]

    assert [feature.name for feature in kb.features] == [
        "Redis Connection Management",
        "Flow (DAG Support)",
    ]
    assert "Connection pooling" in kb.features[0].description


@pytest.mark.asyncio
async def test_writer_fallback_recovers_feature_references_from_memory(
    make_llm, cfg: SwarmConfig
) -> None:
    reset_memory_store()
    store = get_memory_store()
    store.put(
        ("research",),
        "feature:Multi-Head Latent Attention",
        {
            "content": (
                "MLA compresses key/value cache tensors into lower-dimensional latent vectors "
                "so long-context inference uses less memory."
            )
        },
    )
    store.put(("research",), "cross-cutting", {"content": "Architecture notes."})
    try:
        notes = ResearchNotes(topic="DeepSeek", content="", sections={})
        agent = Writer(llm=make_llm(["I need to revise the examples."]), config=cfg)
        output = await agent.run(AgentContext(topic="DeepSeek", research_notes=notes))
        kb: KnowledgeBase = output["knowledge_base"]

        assert [feature.name for feature in kb.features] == ["Multi-Head Latent Attention"]
        assert "compresses key/value cache" in kb.features[0].description
    finally:
        reset_memory_store()


@pytest.mark.asyncio
async def test_writer_parses_metadata(make_llm, cfg: SwarmConfig) -> None:
    writer_json_with_metadata = json.dumps(
        {
            "title": "FastAPI Masterclass",
            "metadata": {
                "category": "Web Frameworks",
                "keyConcepts": ["Routing", "Dependency Injection", "Pydantic Validation"],
                "dependencies": ["fastapi", "uvicorn"],
                "coreUtils": ["APIRouter"],
            },
            "sections": [{"title": t, "content": f"Content for {t}."} for t in REQUIRED_SECTIONS],
        }
    )
    llm = make_llm([writer_json_with_metadata])
    notes = ResearchNotes(topic="FastAPI", content="Draft.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="FastAPI", research_notes=notes)
    output = await agent.run(ctx)
    kb: KnowledgeBase = output["knowledge_base"]
    assert isinstance(kb, KnowledgeBase)
    assert kb.metadata["category"] == "Web Frameworks"
    assert kb.metadata["dependencies"] == ["fastapi", "uvicorn"]
    assert kb.metadata["coreUtils"] == ["APIRouter"]
    assert kb.metadata["keyConcepts"] == ["Routing", "Dependency Injection", "Pydantic Validation"]


@pytest.mark.asyncio
async def test_agent_logs_prompts_and_responses(make_llm, cfg: SwarmConfig, monkeypatch) -> None:
    llm = make_llm([_writer_json("asyncio")])
    notes = ResearchNotes(topic="asyncio", content="Draft.")
    agent = Writer(llm=llm, config=cfg)
    ctx = AgentContext(topic="asyncio", research_notes=notes, run_id="test-run-log")

    written = {}

    class FakePath:
        def __init__(self, *args):
            self.parts = args

        def __truediv__(self, other):
            return FakePath(*self.parts, other)

        def mkdir(self, parents=False, exist_ok=False):
            pass

        def exists(self):
            return False

        def write_text(self, text, encoding=None):
            written["/".join(self.parts)] = text

    monkeypatch.setattr("src.agents.base.Path", FakePath)
    await agent.run(ctx)

    # We should have a prompt and response written for writer
    assert any("writer_prompt" in k for k in written)
    assert any("writer_response" in k for k in written)
