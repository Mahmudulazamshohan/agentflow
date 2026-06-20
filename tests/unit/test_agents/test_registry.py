"""Extensibility test — DummyAgent registered via @register_agent — tasks 6.8."""

from __future__ import annotations

from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from src.agents.base import Agent, AgentContext, AgentOutput
from src.config import SwarmConfig
from src.registry import AGENT_REGISTRY, AgentFactory, UnknownAgentError, register_agent


def test_register_agent_decorator_adds_to_registry() -> None:
    @register_agent("dummy-test-agent")
    class _DummyAgent(Agent):
        name = "dummy-test-agent"

        def build_chain(self) -> Runnable[dict[str, Any], Any]:
            prompt = ChatPromptTemplate.from_messages([("human", "{prompt_text}")])
            return prompt | self._llm | StrOutputParser()

        def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
            return {"prompt_text": "dummy"}

        def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
            return AgentOutput(dummy="ok")

    assert "dummy-test-agent" in AGENT_REGISTRY
    assert AGENT_REGISTRY["dummy-test-agent"] is _DummyAgent


def test_agent_factory_builds_registered_agent() -> None:
    @register_agent("dummy-factory-agent")
    class _DummyFactoryAgent(Agent):
        name = "dummy-factory-agent"

        def build_chain(self) -> Runnable[dict[str, Any], Any]:
            prompt = ChatPromptTemplate.from_messages([("human", "{prompt_text}")])
            return prompt | self._llm | StrOutputParser()

        def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
            return {"prompt_text": "prompt"}

        def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
            return AgentOutput()

    cfg = SwarmConfig()
    llm = FakeListChatModel(responses=["response"])
    instance = AgentFactory.build("dummy-factory-agent", llm=llm, config=cfg)
    assert isinstance(instance, _DummyFactoryAgent)


def test_agent_factory_raises_on_unknown() -> None:
    llm = FakeListChatModel(responses=["x"])
    with pytest.raises(UnknownAgentError, match="Unknown agent"):
        AgentFactory.build("nonexistent-agent-xyz", llm=llm, config=SwarmConfig())


@pytest.mark.asyncio
async def test_dummy_agent_runs_via_factory() -> None:
    """Full cycle: register → factory build → run."""

    @register_agent("dummy-run-agent")
    class _DummyRunAgent(Agent):
        name = "dummy-run-agent"

        def build_chain(self) -> Runnable[dict[str, Any], Any]:
            prompt = ChatPromptTemplate.from_messages([("human", "{prompt_text}")])
            return prompt | self._llm | StrOutputParser()

        def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
            return {"prompt_text": f"Tell me about {context['topic']}"}

        def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
            return AgentOutput(result=output)

    llm = FakeListChatModel(responses=["Here is info."])
    cfg = SwarmConfig()
    agent = AgentFactory.build("dummy-run-agent", llm=llm, config=cfg)
    output = await agent.run(AgentContext(topic="testing"))
    assert output["result"] == "Here is info."
