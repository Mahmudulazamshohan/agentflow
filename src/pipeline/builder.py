"""PipelineBuilder — constructs a LangGraph StateGraph from config + registry."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from langgraph.graph import END, START, StateGraph
from loguru import logger

from src.agents.base import Agent
from src.llm import get_llm
from src.pipeline.state import SwarmState
from src.registry import AgentFactory
from src.skills import SkillLoader
from src.tools.registry import discover_tools, resolve_tools

if TYPE_CHECKING:
    from src.config import SwarmConfig


def build(
    config: SwarmConfig,
    skill_loader: SkillLoader | None = None,
    checkpointer: Any = None,
) -> Any:  # noqa: ANN401
    """Build and compile a LangGraph StateGraph for the swarm pipeline."""
    if skill_loader is None:
        skill_loader = SkillLoader(config.skills_dir)

    # Discover all registered tools (including MCP servers and memory tools)
    discover_tools(
        mcp_servers=config.mcp_servers,
        memory_enabled=config.memory.enabled,
    )

    # import all built-in agents so @register_agent fires
    import src.agents.critic  # noqa: F401
    import src.agents.researcher  # noqa: F401
    import src.agents.writer  # noqa: F401

    graph: StateGraph[SwarmState] = StateGraph(SwarmState)

    def _make_agent(agent_name: str) -> Agent:
        agent_cfg = config.agents.get(agent_name)
        llm = get_llm(config, agent_overrides=agent_cfg)
        guidance = skill_loader.build_guidance_block(agent_cfg.skills)
        tools = resolve_tools(agent_cfg.tools) if agent_cfg.tools else []
        return AgentFactory.build(
            agent_name,
            llm=llm,
            config=config,
            skill_guidance=guidance,
            tools=tools,
        )

    from src.pipeline.nodes import (
        _make_critic_node,
        _make_researcher_node,
        _make_writer_node,
        route_after_critic,
    )

    researcher_enabled = config.agents.researcher.enabled
    critic_enabled = config.agents.critic.enabled

    # Always add writer (required)
    writer = _make_agent("writer")
    graph.add_node("writer", _make_writer_node(writer))  # type: ignore[call-overload]

    # Build the chain: START → researcher? → writer → critic? → END
    prev_node: str = START

    if researcher_enabled:
        researcher = _make_agent("researcher")
        graph.add_node("researcher", _make_researcher_node(researcher))  # type: ignore[call-overload]
        graph.add_edge(prev_node, "researcher")
        prev_node = "researcher"

    graph.add_edge(prev_node, "writer")

    if critic_enabled:
        critic = _make_agent("critic")
        graph.add_node(
            "critic",
            _make_critic_node(
                critic,
                threshold=config.critic.threshold,
                max_retries=config.critic.max_retries,
            ),
        )  # type: ignore[call-overload]
        graph.add_edge("writer", "critic")
        from functools import partial
        route_fn = partial(route_after_critic, max_retries=config.critic.max_retries)
        graph.add_conditional_edges("critic", route_fn, {"writer": "writer", "__end__": END})
    else:
        graph.add_edge("writer", END)

    enabled_stages = [
        s
        for s, e in [
            ("researcher", researcher_enabled),
            ("writer", True),
            ("critic", critic_enabled),
        ]
        if e
    ]
    logger.info("Pipeline graph compiled: {}", " → ".join(enabled_stages))
    return graph.compile(checkpointer=checkpointer)
