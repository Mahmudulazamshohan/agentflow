# Stateful Pipeline Nodes — Examples

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

```python
# Path: src/pipeline/nodes.py
# Purpose: Wrapping agent execution with retry and timeout logic
async def _run_with_retry(agent: Agent, ctx: AgentContext) -> Any:
    for attempt in range(_MAX_RETRIES + 1):
        try:
            result = await asyncio.wait_for(agent.run(ctx), timeout=_AGENT_TIMEOUT)
            return result
        except TimeoutError:
            raise TimeoutError(f"Agent '{agent.name}' timed out")
```
