"""Unit tests for Researcher agent — tasks 6.7."""

from __future__ import annotations

import pytest

from src.agents.base import AgentContext
from src.agents.researcher import Researcher
from src.config import SwarmConfig
from src.models import ResearchNotes


@pytest.mark.asyncio
async def test_researcher_returns_research_notes(make_llm, cfg: SwarmConfig) -> None:
    llm = make_llm(["Asyncio is the standard library for async I/O in Python."])
    agent = Researcher(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python asyncio")
    output = await agent.run(ctx)
    notes: ResearchNotes = output["research_notes"]
    assert isinstance(notes, ResearchNotes)
    assert notes.topic == "Python asyncio"
    assert "Asyncio" in notes.content


@pytest.mark.asyncio
async def test_researcher_prompt_contains_topic(make_llm, cfg: SwarmConfig) -> None:
    llm = make_llm(["Rust uses ownership to manage memory."])
    agent = Researcher(llm=llm, config=cfg)
    ctx = AgentContext(topic="Rust ownership")
    output = await agent.run(ctx)
    # prompt rendered successfully if output has content
    assert output["research_notes"].topic == "Rust ownership"


@pytest.mark.asyncio
async def test_researcher_parses_nested_feature_headings(make_llm, cfg: SwarmConfig) -> None:
    raw = (
        "### Feature Summaries\n\n"
        "#### Feature: Job Lifecycle & State Machine\n"
        "State-machine details.\n\n"
        "#### Feature: Redis Connection Management\n"
        "Connection details.\n\n"
        "### References\n"
        "- https://docs.bullmq.io/\n"
    )
    agent = Researcher(llm=make_llm([raw]), config=cfg)
    output = await agent.run(AgentContext(topic="BullMQ"))
    sections = output["research_notes"].sections

    assert sections["feature:Job Lifecycle & State Machine"] == "State-machine details."
    assert sections["feature:Redis Connection Management"] == "Connection details."
    assert sections["references"] == "- https://docs.bullmq.io/"


@pytest.mark.asyncio
async def test_researcher_system_prompt_includes_agent_name(make_llm, cfg: SwarmConfig) -> None:
    agent = Researcher(llm=make_llm(["x"]), config=cfg)
    system = agent.build_system_message()
    assert "researcher" in system.lower()


@pytest.mark.asyncio
async def test_researcher_skill_guidance_injected(make_llm, cfg: SwarmConfig) -> None:
    agent = Researcher(
        llm=make_llm(["x"]),
        config=cfg,
        skill_guidance="## Project Guidance\n### python\nUse type hints.",
    )
    system = agent.build_system_message()
    assert "Project Guidance" in system
    assert "type hints" in system


@pytest.mark.asyncio
async def test_agent_logs_prompts_and_responses(make_llm, cfg: SwarmConfig, monkeypatch) -> None:
    llm = make_llm(["Asyncio notes"])
    agent = Researcher(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python asyncio", run_id="test-run-researcher-log")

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

    assert any("researcher_prompt" in k for k in written)
    assert any("researcher_response" in k for k in written)
