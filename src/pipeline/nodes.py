"""LangGraph node functions — one per agent with retry on failure."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from typing import TYPE_CHECKING, Any

from loguru import logger

from src.agents.base import AgentContext

from src.pipeline.state import SwarmState

if TYPE_CHECKING:
    from src.agents.base import Agent

_NodeFn = Callable[["SwarmState"], Coroutine[Any, Any, dict[str, Any]]]

_MAX_RETRIES = 1  # only retry transient errors, not timeouts
_RETRY_DELAY = 2.0
# Give agents 3× the Ollama request_timeout so the LLM times out first,
# not the node wrapper. This prevents silent hangs becoming hard failures.
_AGENT_TIMEOUT = 3600.0  # 1 hour ceiling — Ollama's own request_timeout fires first


async def _run_with_retry(agent: Agent, ctx: AgentContext) -> Any:
    """Run agent with retry on transient failures. Enforces per-call timeout."""
    last_exc: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            result = await asyncio.wait_for(agent.run(ctx), timeout=_AGENT_TIMEOUT)
            return result
        except TimeoutError:
            # Hard ceiling hit — don't retry timeouts, they just waste more time
            msg = f"Agent '{agent.name}' timed out after {_AGENT_TIMEOUT:.0f}s"
            logger.error("[{}] timed out after {:.0f}s — not retrying", agent.name, _AGENT_TIMEOUT)
            raise TimeoutError(msg) from None
        except Exception as exc:
            last_exc = exc
            if attempt < _MAX_RETRIES:
                logger.warning(
                    "[{}] attempt {}/{} failed ({}), retrying in {:.0f}s",
                    agent.name,
                    attempt + 1,
                    _MAX_RETRIES + 1,
                    exc,
                    _RETRY_DELAY,
                )
                await asyncio.sleep(_RETRY_DELAY)
            else:
                logger.error(
                    "[{}] all {} attempts failed: {}",
                    agent.name,
                    _MAX_RETRIES + 1,
                    exc,
                )
    raise last_exc  # type: ignore[misc]


def _make_researcher_node(agent: Agent) -> _NodeFn:
    async def researcher_node(state: SwarmState) -> dict[str, Any]:
        ctx = AgentContext(topic=state["topic"], run_id=state.get("run_id", ""))
        output = await _run_with_retry(agent, ctx)
        return {"research_notes": output["research_notes"]}

    return researcher_node


def _make_writer_node(agent: Agent) -> _NodeFn:
    async def writer_node(state: SwarmState) -> dict[str, Any]:
        feedback = state.get("writer_feedback", "")
        ctx = AgentContext(
            topic=state["topic"],
            run_id=state.get("run_id", ""),
            research_notes=state.get("research_notes"),
            writer_feedback=feedback,
            critic_report=state.get("critic_report"),
        )
        output = await _run_with_retry(agent, ctx)
        # Archive the current KB so the critic can compare old vs. new on retry.
        # Do NOT clear critic_report here — it belongs in state until the critic
        # overwrites it, so the writer can reference it via get_chain_inputs.
        return {
            "previous_knowledge_base": state.get("knowledge_base"),
            "knowledge_base": output["knowledge_base"],
        }

    return writer_node


def _make_critic_node(agent: Agent, threshold: float = 0.75, max_retries: int = 1) -> _NodeFn:
    async def critic_node(state: SwarmState) -> dict[str, Any]:
        ctx = AgentContext(
            topic=state["topic"],
            run_id=state.get("run_id", ""),
            knowledge_base=state.get("knowledge_base"),
            previous_knowledge_base=state.get("previous_knowledge_base"),
        )
        output = await _run_with_retry(agent, ctx)
        report = output["critic_report"]
        retries = state.get("critic_retries", 0)
        feedback = report.feedback if not report.approved and retries < max_retries else ""
        return {
            "critic_report": report,
            "critic_retries": retries + (1 if not report.approved else 0),
            "writer_feedback": feedback,
        }

    return critic_node


def route_after_critic(state: SwarmState, max_retries: int = 1) -> str:
    """Conditional edge: re-run writer if critic rejected and retries remain."""
    report = state.get("critic_report")
    retries = state.get("critic_retries", 0)
    if report and not report.approved and retries <= max_retries:
        logger.info("[pipeline] critic rejected (score={:.2f}), re-running writer", report.score)
        return "writer"
    return "__end__"


NODE_FACTORY = {
    "researcher": _make_researcher_node,
    "critic": _make_critic_node,
    "writer": _make_writer_node,
}
