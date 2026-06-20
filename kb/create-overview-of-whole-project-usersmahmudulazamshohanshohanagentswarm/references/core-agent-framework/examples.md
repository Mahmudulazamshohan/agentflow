# Core Agent Framework — Examples

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

```python
# Path: src/agents/base.py
# Purpose: Base class implementing the core execution loop for all agents
class Agent(abc.ABC):
    async def _run_with_tools(self, context: AgentContext) -> str:
        # Logic to handle tool-calling loops and streaming
        for iteration in range(self.MAX_TOOL_ITERATIONS):
            async for chunk in llm_with_tools.astream(messages):
                # Emit thinking events if reasoning content is present
                reasoning = chunk.additional_kwargs.get("reasoning_content", "")
                if reasoning:
                    bus.emit("agent:thinking", AgentThinkingEvent(...))
```
