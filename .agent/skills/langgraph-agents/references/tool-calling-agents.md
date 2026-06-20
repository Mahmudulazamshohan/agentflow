# Tool Calling Agents

## Overview

LangGraph agents can call tools during execution. Agentflow implements a **tool-calling loop** inside the `Agent.run()` template method, using LangChain's `bind_tools` API.

## Architecture

```
Agent._run_with_tools(context)
  ├── Build messages: [SystemMessage, HumanMessage]
  ├── Bind tools: llm.bind_tools(self._tools)
  └── Loop (max MAX_TOOL_ITERATIONS):
       ├── response = llm_with_tools.ainvoke(messages)
       ├── If no tool_calls → return response.content
       ├── For each tool_call:
       │    ├── Execute tool
       │    ├── Emit thinking event
       │    └── Append ToolMessage
       └── Append AIMessage + ToolMessages to history
```

## Tool Registration

### Built-in Tools

Tools are registered via `register_tool()` in `src/tools/registry.py`:

```python
from langchain_core.tools import BaseTool
from src.tools.registry import register_tool

TOOL_REGISTRY: dict[str, BaseTool] = {}

def register_tool(tool: BaseTool) -> BaseTool:
    TOOL_REGISTRY[tool.name] = tool
    return tool
```

### Tool Discovery

```python
def discover_tools(mcp_servers=None, memory_enabled=True):
    import src.tools.web_search   # registers web_search tool
    import src.tools.load_skill   # registers load_skill tool

    if memory_enabled:
        from src.memory.tools import create_memory_tools
        for tool in create_memory_tools():
            register_tool(tool)

    if mcp_servers:
        from src.tools.mcp_provider import discover_mcp_tools
        discover_mcp_tools(mcp_servers)
```

### Tool Resolution

Agents specify tools by name in config:

```yaml
agents:
  researcher:
    tools:
      - web_search
      - memory_search
```

```python
tools = resolve_tools(agent_cfg.tools) if agent_cfg.tools else []
agent = AgentFactory.build(name, llm=llm, tools=tools, ...)
```

## The Tool-Calling Loop

```python
async def _run_with_tools(self, context: AgentContext) -> str:
    messages = [
        SystemMessage(content=self.build_system_message()),
        HumanMessage(content=inputs.get("prompt_text", "")),
    ]
    llm_with_tools = self._llm.bind_tools(self._tools)

    for iteration in range(self.MAX_TOOL_ITERATIONS):
        response: AIMessage = await llm_with_tools.ainvoke(messages)

        # Check for reasoning content (Qwen3, DeepSeek)
        reasoning = response.additional_kwargs.get("reasoning_content", "")
        if reasoning:
            bus.emit("agent:thinking", AgentThinkingEvent(...))

        # No tool calls = done
        if not response.tool_calls:
            return str(response.content)

        # Execute tool calls
        messages.append(response)  # AIMessage with tool_calls
        for tool_call in response.tool_calls:
            tool_msg = await self._execute_tool(tool_call)
            messages.append(tool_msg)  # ToolMessage with result

    # Max iterations: force final response without tools
    final_response = await self._llm.ainvoke(messages)
    return str(final_response.content)
```

## Tool Execution

```python
async def _execute_tool(self, tool_call: dict) -> ToolMessage:
    tools_map = self._get_tools_by_name()  # {name: BaseTool}
    tool_name = tool_call["name"]
    tool_args = tool_call.get("args", {})
    tool_id = tool_call.get("id", "")

    if tool_name not in tools_map:
        return ToolMessage(content=f"Error: Tool '{tool_name}' not found.", tool_call_id=tool_id)

    try:
        result = await tool_instance.ainvoke(tool_args)
        return ToolMessage(content=str(result), tool_call_id=tool_id)
    except Exception as exc:
        return ToolMessage(content=f"Error: {exc}", tool_call_id=tool_id)
```

## Creating a Custom Tool

### Using @tool decorator

```python
from langchain_core.tools import tool
from src.tools.registry import register_tool

@tool
def web_search(query: str) -> str:
    """Search the web for information about a topic."""
    # implementation
    return results

register_tool(web_search)
```

### Using BaseTool subclass

```python
from langchain_core.tools import BaseTool
from pydantic import Field

class WebSearchTool(BaseTool):
    name: str = "web_search"
    description: str = "Search the web for information"

    async def _arun(self, query: str) -> str:
        # async implementation
        return results

    def _run(self, query: str) -> str:
        raise NotImplementedError("Use async")
```

## Runtime Context for Tools

Tools access runtime context via `contextvars`:

```python
from src.context import get_current_context

@tool
async def memory_store(key: str, content: str) -> str:
    """Store information in long-term memory."""
    ctx = get_current_context()
    store = ctx.store
    namespace = MemoryNamespace.for_agent(ctx.agent_name, ctx.run_id)
    await store.aput(namespace, key, {"content": content})
    return f"Stored '{key}' in memory"
```

The `SwarmContext` is set before tool execution:

```python
swarm_ctx = SwarmContext(
    run_id=run_id,
    topic=context.get("topic", ""),
    agent_name=self.name,
    user_id=context.get("user_id", ""),
    store=get_memory_store(),
    metadata=dict(context),
)
token = set_current_context(swarm_ctx)
try:
    # ... tool calling loop ...
finally:
    reset_context(token)
```

## MCP Server Integration

External MCP (Model Context Protocol) tools are configured in YAML:

```yaml
mcp_servers:
  filesystem:
    transport: stdio
    command: npx
    args: ["@anthropic/mcp-filesystem"]
    env:
      HOME: /home/user
```

Discovered via `discover_mcp_tools()` and registered in `TOOL_REGISTRY`.

## Message Flow in Tool Calling

```
[SystemMessage]  ← system prompt
[HumanMessage]   ← user/agent prompt

→ LLM responds with AIMessage containing tool_calls
[AIMessage(tool_calls=[{name: "web_search", args: {query: "..."}}])]

→ Execute each tool, get results
[ToolMessage(content="results...", tool_call_id="...")]

→ LLM sees tool results and either:
  - Makes more tool calls
  - Returns final text response (no tool_calls)
```

## Best Practices

1. **Set `MAX_TOOL_ITERATIONS`** — prevent infinite tool loops (default: 10)
2. **Always handle missing tools gracefully** — return error ToolMessage, don't crash
3. **Emit thinking events** for tool calls — UI needs visibility
4. **Force final response** after max iterations — call LLM without tools bound
5. **Use `ainvoke` not `_arun`** — LangChain's `ainvoke` handles serialization
6. **Tools should be stateless** — use `SwarmContext` for runtime state
7. **Return string from tools** — LLMs consume text, not complex objects
