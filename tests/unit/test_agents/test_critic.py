"""Unit tests for Critic agent — verifies dynamic scoring and config thresholds."""

from __future__ import annotations

import json
import pytest

from src.agents.base import AgentContext
from src.agents.critic import Critic
from src.config import SwarmConfig
from src.models import CriticReport, KnowledgeBase, KnowledgeSection, REQUIRED_SECTIONS


def _critic_json(score: float, feedback: str = "Good job", approved: bool | None = None) -> str:
    data = {
        "score": score,
        "feedback": feedback,
        "weak_sections": ["Examples"] if score < 0.8 else [],
    }
    if approved is not None:
        data["approved"] = approved
    return json.dumps(data)


def _make_valid_kb(topic: str) -> KnowledgeBase:
    sections = [KnowledgeSection(title=name, content=f"Content for {name}") for name in REQUIRED_SECTIONS]
    return KnowledgeBase(topic=topic, title=f"{topic} Guide", sections=sections)


@pytest.mark.asyncio
async def test_critic_approved_with_high_score(make_llm, cfg: SwarmConfig) -> None:
    # Default threshold is 0.70. A score of 0.80 should be approved
    llm = make_llm([_critic_json(0.80)])
    agent = Critic(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python asyncio", knowledge_base=_make_valid_kb("Python asyncio"))
    output = await agent.run(ctx)
    report: CriticReport = output["critic_report"]
    assert isinstance(report, CriticReport)
    assert report.score == 0.80
    assert report.approved is True


@pytest.mark.asyncio
async def test_critic_rejected_with_low_score(make_llm, cfg: SwarmConfig) -> None:
    # Default threshold is 0.70. A score of 0.65 should be rejected
    llm = make_llm([_critic_json(0.65)])
    agent = Critic(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python asyncio", knowledge_base=_make_valid_kb("Python asyncio"))
    output = await agent.run(ctx)
    report: CriticReport = output["critic_report"]
    assert report.score == 0.65
    assert report.approved is False


@pytest.mark.asyncio
async def test_critic_respects_custom_threshold(make_llm, cfg: SwarmConfig) -> None:
    # 1. Custom high threshold: 0.90. Score of 0.80 is rejected
    cfg.critic.threshold = 0.90
    llm = make_llm([_critic_json(0.80)])
    agent = Critic(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python", knowledge_base=_make_valid_kb("Python"))
    output = await agent.run(ctx)
    assert output["critic_report"].approved is False

    # 2. Custom low threshold: 0.50. Score of 0.60 is approved
    cfg.critic.threshold = 0.50
    llm2 = make_llm([_critic_json(0.60)])
    agent2 = Critic(llm=llm2, config=cfg)
    output2 = await agent2.run(ctx)
    assert output2["critic_report"].approved is True


@pytest.mark.asyncio
async def test_critic_regex_fallback_respects_threshold(make_llm, cfg: SwarmConfig) -> None:
    # Non-JSON response triggers regex fallback
    raw_response = 'The "score": 0.65. Feedback: needs improvement.'
    cfg.critic.threshold = 0.60
    llm = make_llm([raw_response])
    agent = Critic(llm=llm, config=cfg)
    ctx = AgentContext(topic="Python", knowledge_base=_make_valid_kb("Python"))
    output = await agent.run(ctx)
    report = output["critic_report"]
    assert report.score == 0.65
    assert report.approved is True

    # Higher threshold makes it rejected
    cfg.critic.threshold = 0.70
    llm2 = make_llm([raw_response])
    agent2 = Critic(llm=llm2, config=cfg)
    output2 = await agent2.run(ctx)
    assert output2["critic_report"].approved is False


@pytest.mark.asyncio
async def test_agent_logs_prompts_and_responses(make_llm, cfg: SwarmConfig, monkeypatch) -> None:
    llm = make_llm([_critic_json(0.80)])
    agent = Critic(llm=llm, config=cfg)
    ctx = AgentContext(
        topic="Python asyncio",
        knowledge_base=_make_valid_kb("Python asyncio"),
        run_id="test-run-critic-log",
    )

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

    assert any("critic_prompt" in k for k in written)
    assert any("critic_response" in k for k in written)

