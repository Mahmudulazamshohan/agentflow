# Node and Edge Patterns

## Node Functions

### The Thin Node Pattern

Node functions in Agentflow are **thin wrappers** that:
1. Extract context from state
2. Call the agent
3. Return a partial state dict

```python
from src.agents.base import Agent, AgentContext
from src.pipeline.state import SwarmState

def _make_researcher_node(agent: Agent) -> Callable:
    async def researcher_node(state: SwarmState) -> dict[str, Any]:
        ctx = AgentContext(topic=state["topic"], run_id=state.get("run_id", ""))
        output = await _run_with_retry(agent, ctx)
        return {"research_notes": output["research_notes"]}
    return researcher_node
```

### Node Factory Pattern

Use closure-based factories to inject the agent instance:

```python
NODE_FACTORY = {
    "researcher": _make_researcher_node,
    "synthesizer": _make_synthesizer_node,
    "critic": _make_critic_node,
    "writer": _make_writer_node,
}

# Usage in builder:
node_fn = NODE_FACTORY["researcher"](agent_instance)
graph.add_node("researcher", node_fn)
```

### Utility Nodes

Non-agent nodes for simple state mutations:

```python
def _increment_retry(state: SwarmState) -> dict[str, Any]:
    return {"retry_count": state.get("retry_count", 0) + 1}

graph.add_node("increment_retry", _increment_retry)
```

## Edge Patterns

### Linear Edges

```python
graph.add_edge(START, "researcher")
graph.add_edge("researcher", "synthesizer")
graph.add_edge("writer", END)
```

### Conditional Edges

Return the **destination key** based on state:

```python
def route_after_critic(state: SwarmState) -> str:
    report = state.get("critic_report")
    if report and report.approved:
        return "writer"
    if state.get("retry_count", 0) < max_retries:
        return "synthesizer"
    return "writer"  # fallback

graph.add_conditional_edges(
    "critic",
    route_after_critic,
    {
        "synthesizer": "increment_retry",  # remap: "synthesizer" → goes to increment_retry first
        "writer": "writer",
    },
)
graph.add_edge("increment_retry", "synthesizer")  # then back to synthesizer
```

### The Mapping Parameter

The third argument to `add_conditional_edges` is a **routing map**:
- Keys = values returned by the routing function
- Values = actual node names to route to

This enables **intermediate nodes** (like `increment_retry`) between the routing decision and the target.

## Retry Loop Pattern

The critic retry loop is the most important pattern in Agentflow:

```
critic → (not approved) → increment_retry → synthesizer → critic → ...
critic → (approved) → writer
critic → (max retries) → writer (proceed anyway)
```

### Implementation

```python
def _quality_gate(max_retries: int, on_quality_fail: str) -> Callable:
    def _gate(state: SwarmState) -> str:
        report = state.get("critic_report")
        retry_count = state.get("retry_count", 0)

        if report and report.approved:
            return "writer"

        if on_quality_fail == "abort":
            raise PipelineAbortError(f"score={report.score:.2f}")

        if on_quality_fail == "skip":
            logger.warning("Skipping to writer (score={:.2f})", report.score)
            return "writer"

        # regenerate_previous (default)
        if retry_count < max_retries:
            logger.info("Retry {}/{} (score={:.2f})", retry_count + 1, max_retries, report.score)
            return "synthesizer"

        logger.warning("Max retries reached (score={:.2f}), proceeding", report.score)
        return "writer"

    return _gate
```

### Quality Fail Strategies

| Strategy | Behavior |
|----------|----------|
| `regenerate_previous` | Loop back to synthesizer (up to `max_retries` times) |
| `skip` | Proceed to writer regardless of score |
| `abort` | Raise `PipelineAbortError` — hard fail |

## Dynamic Graph Construction

Build the graph conditionally based on which agents are enabled:

```python
def build(config: SwarmConfig) -> Any:
    graph = StateGraph(SwarmState)

    # Writer is always required
    graph.add_node("writer", _make_writer_node(writer_agent))

    prev_node = START

    if config.agents.researcher.enabled:
        graph.add_node("researcher", _make_researcher_node(researcher_agent))
        graph.add_edge(prev_node, "researcher")
        prev_node = "researcher"

    if config.agents.synthesizer.enabled:
        graph.add_node("synthesizer", _make_synthesizer_node(synthesizer_agent))
        graph.add_edge(prev_node, "synthesizer")
        prev_node = "synthesizer"

    if config.agents.critic.enabled and config.agents.synthesizer.enabled:
        graph.add_node("critic", _make_critic_node(critic_agent))
        graph.add_node("increment_retry", _increment_retry)
        graph.add_edge(prev_node, "critic")
        graph.add_conditional_edges("critic", gate, {
            "synthesizer": "increment_retry",
            "writer": "writer",
        })
        graph.add_edge("increment_retry", "synthesizer")
    else:
        graph.add_edge(prev_node, "writer")

    graph.add_edge("writer", END)
    return graph.compile()
```

## Node Retry with Timeout

Wrap agent calls with retry + timeout at the node level:

```python
_MAX_RETRIES = 1
_RETRY_DELAY = 2.0
_AGENT_TIMEOUT = 1200.0  # 20 min ceiling

async def _run_with_retry(agent: Agent, ctx: AgentContext) -> Any:
    last_exc = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            return await asyncio.wait_for(agent.run(ctx), timeout=_AGENT_TIMEOUT)
        except asyncio.TimeoutError:
            raise TimeoutError(f"Agent '{agent.name}' timed out") from None
        except Exception as exc:
            last_exc = exc
            if attempt < _MAX_RETRIES:
                logger.warning("[{}] attempt {}/{} failed, retrying", agent.name, attempt + 1, _MAX_RETRIES + 1)
                await asyncio.sleep(_RETRY_DELAY)
    raise last_exc
```

### Key Decisions

- **Don't retry timeouts** — they just waste more time
- **Set timeout higher than LLM timeout** — let the LLM timeout fire first (Ollama's 300s vs node's 1200s)
- **Retry is at node level, not agent level** — agents stay pure, nodes handle resilience

## Bypassing Disabled Stages

When a stage is disabled, the pipeline short-circuits:

```python
# Config: researcher=enabled, synthesizer=disabled, critic=disabled
# Result: START → researcher → writer → END

# Config: all disabled except writer
# Result: START → writer → END (writer uses topic directly)
```

The Writer agent handles missing `synthesis_draft` gracefully:

```python
def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
    draft: SynthesisDraft = context["synthesis_draft"]
    # If draft is None, writer works from topic alone
```
