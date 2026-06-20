# Multi-Agent Orchestration (LangGraph) — Examples

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

```python
# Path: src/pipeline/nodes.py
# Purpose: Conditional routing based on Critic's evaluation
def route_after_critic(state: SwarmState, max_retries: int = 1) -> str:
    report = state.get("critic_report")
    retries = state.get("critic_retries", 0)
    if report and not report.approved and retries <= max_retries:
        logger.info("[pipeline] critic rejected (score={:.2f}), re-running writer", report.score)
        return "writer"
    return "__end__"
```
