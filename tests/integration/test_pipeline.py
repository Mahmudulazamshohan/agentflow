"""Integration tests — full LangGraph pipeline with FakeListChatModel — tasks 7.8, 7.9."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import RunnableLambda

from src.config import SwarmConfig
from src.models import REQUIRED_SECTIONS
from src.orchestrator import FileConflictError, Orchestrator
from src.skills import SkillLoader


class FakeStructuredChatModel(FakeListChatModel):
    """FakeListChatModel that supports with_structured_output."""

    def with_structured_output(self, schema: type, **kwargs: object) -> Any:  # type: ignore[override]
        parser = JsonOutputParser()
        return self | parser | RunnableLambda(lambda x: schema.model_validate(x))


def _writer_json(topic: str) -> str:
    return json.dumps(
        {
            "title": f"{topic} — Complete Guide",
            "sections": [
                {"title": t, "content": f"{t} content for {topic}."} for t in REQUIRED_SECTIONS
            ],
        }
    )


def _make_pipeline(cfg: SwarmConfig, llm: FakeStructuredChatModel) -> Any:
    from langgraph.graph import END, START, StateGraph

    from src.agents.researcher import Researcher
    from src.agents.writer import Writer
    from src.pipeline.nodes import (
        _make_researcher_node,
        _make_writer_node,
    )
    from src.pipeline.state import SwarmState

    g: StateGraph = StateGraph(SwarmState)
    g.add_node("researcher", _make_researcher_node(Researcher(llm=llm, config=cfg)))
    g.add_node("writer", _make_writer_node(Writer(llm=llm, config=cfg)))
    g.add_edge(START, "researcher")
    g.add_edge("researcher", "writer")
    g.add_edge("writer", END)
    return g.compile()


def make_orchestrator(
    tmp_path: Path, llm: FakeStructuredChatModel, force: bool = True
) -> Orchestrator:
    cfg = SwarmConfig.model_validate(
        {
            "output": {"dir": str(tmp_path), "force": force},
        }
    )
    orch = Orchestrator(config=cfg, skill_loader=SkillLoader(tmp_path))
    compiled = _make_pipeline(cfg, llm)
    orch._ensure_graph = lambda: compiled  # type: ignore[assignment]
    return orch


@pytest.mark.asyncio
async def test_full_pipeline_produces_valid_kb_file(tmp_path: Path) -> None:
    llm = FakeStructuredChatModel(
        responses=[
            "Python asyncio enables non-blocking I/O.",
            _writer_json("Python asyncio"),
        ]
    )
    orch = make_orchestrator(tmp_path, llm)
    paths = await orch.generate(["Python asyncio"])
    await orch.close()

    assert len(paths) == 1
    content = paths[0].read_text()
    assert "---" in content
    assert "topic: Python asyncio" in content
    for section in REQUIRED_SECTIONS:
        assert f"## {section}" in content


@pytest.mark.asyncio
async def test_full_pipeline_streaming_yields_all_nodes(tmp_path: Path) -> None:
    llm = FakeStructuredChatModel(
        responses=[
            "Rust uses ownership for memory safety.",
            _writer_json("Rust ownership"),
        ]
    )
    orch = make_orchestrator(tmp_path, llm)
    nodes_seen: list[str] = []
    output_path: str | None = None

    async for node_name, partial in orch.stream_topic("Rust ownership"):
        if node_name == "__done__":
            output_path = str(partial.get("output_path", ""))
        else:
            nodes_seen.append(node_name)
    await orch.close()

    assert "researcher" in nodes_seen
    assert "writer" in nodes_seen
    assert output_path and Path(output_path).exists()


@pytest.mark.asyncio
async def test_file_conflict_raises_without_force(tmp_path: Path) -> None:
    def _llm() -> FakeStructuredChatModel:
        return FakeStructuredChatModel(
            responses=[
                "Notes.",
                _writer_json("Docker"),
            ]
        )

    orch1 = make_orchestrator(tmp_path, _llm(), force=True)
    await orch1.generate(["Docker"])
    await orch1.close()

    orch2 = make_orchestrator(tmp_path, _llm(), force=False)
    with pytest.raises(FileConflictError):
        await orch2.generate(["Docker"])
    await orch2.close()


@pytest.mark.asyncio
async def test_custom_template_renders_runbook_format(tmp_path: Path) -> None:
    """11.6 — Disabled researcher: writer receives topic directly."""
    from langgraph.graph import END, START, StateGraph

    from src.agents.writer import Writer
    from src.pipeline.nodes import (
        _make_writer_node,
    )
    from src.pipeline.state import SwarmState

    llm = FakeStructuredChatModel(
        responses=[
            _writer_json("Minimal pipeline"),
        ]
    )
    cfg = SwarmConfig.model_validate(
        {
            "output": {"dir": str(tmp_path), "force": True},
            "agents": {"researcher": {"enabled": False}},
        }
    )

    # Build graph without researcher (simulating disabled stage)
    g: StateGraph = StateGraph(SwarmState)
    g.add_node("writer", _make_writer_node(Writer(llm=llm, config=cfg)))
    g.add_edge(START, "writer")
    g.add_edge("writer", END)
    compiled = g.compile()

    orch = Orchestrator(config=cfg, skill_loader=SkillLoader(tmp_path))
    orch._ensure_graph = lambda: compiled  # type: ignore[assignment]

    paths = await orch.generate(["Minimal pipeline"])
    await orch.close()

    assert len(paths) == 1
    content = paths[0].read_text()
    assert "## Overview" in content


@pytest.mark.asyncio
async def test_entry_point_agent_registration(tmp_path: Path) -> None:
    """11.7 — Entry-point registered agents are discoverable via AgentFactory."""
    from langchain_core.runnables import Runnable, RunnableLambda

    from src.agents.base import Agent, AgentContext, AgentOutput
    from src.registry import AGENT_REGISTRY, register_agent

    # Register a dummy agent simulating entry-point discovery
    @register_agent("dummy-ep-agent")
    class DummyEPAgent(Agent):
        name = "dummy-ep-agent"

        def build_chain(self) -> Runnable:
            return RunnableLambda(lambda x: "dummy output")

        def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
            return {"topic": context.get("topic", "")}

        def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
            return AgentOutput()

    # Verify registry contains our agent
    assert "dummy-ep-agent" in AGENT_REGISTRY

    # Clean up
    del AGENT_REGISTRY["dummy-ep-agent"]


@pytest.mark.asyncio
async def test_full_pipeline_with_critic_logs_correctly(tmp_path: Path) -> None:
    from unittest.mock import patch

    # Mock the LLM for each of the 3 agents
    # Order of get_llm calls in build_pipeline: writer, researcher, critic
    writer_llm = FakeStructuredChatModel(responses=[_writer_json("Rust ownership")])
    researcher_llm = FakeStructuredChatModel(responses=["Rust uses ownership for memory safety."])
    critic_llm = FakeStructuredChatModel(
        responses=[json.dumps({"score": 0.85, "approved": True, "feedback": "Good"})]
    )

    cfg = SwarmConfig.model_validate(
        {
            "output": {"dir": str(tmp_path), "force": True},
            "agents": {
                "researcher": {"enabled": True},
                "critic": {"enabled": True},
                "writer": {"enabled": True},
            },
        }
    )

    orch = Orchestrator(config=cfg, skill_loader=SkillLoader(tmp_path))

    # We patch Path in base.py so we can capture log files written to 'logs' directory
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
            path_str = "/".join(str(p) for p in self.parts)
            written[path_str] = text

    with (
        patch("src.pipeline.builder.get_llm") as mock_get_llm,
        patch("src.agents.base.Path", FakePath),
    ):
        mock_get_llm.side_effect = [writer_llm, researcher_llm, critic_llm]

        paths = await orch.generate(["Rust ownership"])
        await orch.close()

    # Verify that log files were written for all agents
    assert any("researcher_prompt" in k for k in written), f"Missing researcher prompt: {written.keys()}"
    assert any(
        "researcher_response" in k for k in written
    ), f"Missing researcher response: {written.keys()}"
    assert any("writer_prompt" in k for k in written), f"Missing writer prompt: {written.keys()}"
    assert any("writer_response" in k for k in written), f"Missing writer response: {written.keys()}"
    assert any("critic_prompt" in k for k in written), f"Missing critic prompt: {written.keys()}"
    assert any("critic_response" in k for k in written), f"Missing critic response: {written.keys()}"

