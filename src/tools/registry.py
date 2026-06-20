"""Tool registry — register and resolve tools by name."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool
from loguru import logger

TOOL_REGISTRY: dict[str, BaseTool] = {}


def register_tool(tool: BaseTool) -> BaseTool:
    """Register a tool instance into the global registry."""
    TOOL_REGISTRY[tool.name] = tool
    logger.debug("Registered tool: '{}'", tool.name)
    return tool


def resolve_tools(names: list[str]) -> list[BaseTool]:
    """Resolve a list of tool names to BaseTool instances.

    Raises KeyError if a tool name is not found.
    """
    tools: list[BaseTool] = []
    for name in names:
        if name not in TOOL_REGISTRY:
            available = list(TOOL_REGISTRY.keys())
            raise KeyError(f"Unknown tool '{name}'. Available: {available}")
        tools.append(TOOL_REGISTRY[name])
    return tools


def discover_tools(mcp_servers: dict[str, Any] | None = None, memory_enabled: bool = True) -> None:
    """Import all built-in tool modules to fire registrations."""
    import src.tools.codebase_analysis  # noqa: F401
    import src.tools.critic_tools  # noqa: F401
    import src.tools.extraction  # noqa: F401
    import src.tools.load_skill  # noqa: F401
    import src.tools.web_search  # noqa: F401
    import src.tools.writer_tools  # noqa: F401

    if memory_enabled:
        from src.memory.tools import create_memory_tools

        for tool in create_memory_tools():
            register_tool(tool)

    if mcp_servers:
        from src.tools.mcp_provider import discover_mcp_tools

        discover_mcp_tools(mcp_servers)
