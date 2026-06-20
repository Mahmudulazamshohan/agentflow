"""MCP tool provider — loads tools from MCP servers into the tool registry.

Reusable pattern: configure MCP servers in agentflow.yaml, tools auto-register
at discovery time and become available to agents like any other tool.

Supports stdio and HTTP transports via langchain-mcp-adapters.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, cast

from langchain_core.tools import BaseTool
from loguru import logger

from src.tools.registry import register_tool

if TYPE_CHECKING:
    from src.config import MCPServerConfig


async def _load_mcp_tools(servers: dict[str, MCPServerConfig]) -> list[BaseTool]:
    """Connect to MCP servers and retrieve tools as LangChain BaseTool instances.

    Servers that fail to connect are skipped with a warning so built-in tools still work.
    """
    from langchain_mcp_adapters.client import MultiServerMCPClient

    client_config: dict[str, dict[str, Any]] = {}
    for name, srv in servers.items():
        entry: dict[str, Any] = {"transport": srv.transport}
        if srv.transport == "stdio":
            entry["command"] = srv.command
            entry["args"] = srv.args or []
            if srv.env:
                entry["env"] = srv.env
        elif srv.transport in ("http", "sse"):
            entry["url"] = srv.url
            if srv.headers:
                entry["headers"] = srv.headers
        else:
            logger.warning("MCP server '{}': unknown transport '{}' — skipping", name, srv.transport)
            continue
        client_config[name] = entry

    if not client_config:
        return []

    all_tools: list[BaseTool] = []
    for name, cfg in client_config.items():
        try:
            client = MultiServerMCPClient(cast(Any, {name: cfg}))
            tools = await client.get_tools()
            logger.info("MCP server '{}': loaded {} tools", name, len(tools))
            all_tools.extend(tools)
        except Exception as exc:
            logger.warning("MCP server '{}' failed to load — skipping. Error: {}", name, exc)

    return all_tools


def discover_mcp_tools(servers: dict[str, MCPServerConfig]) -> None:
    """Discover and register MCP tools into the global tool registry.

    Safe to call synchronously — creates event loop if needed.
    """
    if not servers:
        return

    try:
        loop = asyncio.get_running_loop()
        # Already in async context — schedule as task
        loop.create_task(_register_mcp_tools_async(servers))
    except RuntimeError:
        # No running loop — run synchronously
        tools = asyncio.run(_load_mcp_tools(servers))
        for tool in tools:
            register_tool(tool)


async def discover_mcp_tools_async(servers: dict[str, MCPServerConfig]) -> None:
    """Async version — use when already in async context."""
    await _register_mcp_tools_async(servers)


async def _register_mcp_tools_async(servers: dict[str, MCPServerConfig]) -> None:
    """Load and register MCP tools asynchronously."""
    try:
        tools = await _load_mcp_tools(servers)
        for tool in tools:
            register_tool(tool)
    except Exception as exc:
        logger.error("Failed to load MCP tools: {}", exc)
