# StateGraph Fundamentals

## State Schema Design

LangGraph uses `TypedDict` as the state container. Every node reads from and writes partial updates to this shared state.

### Rules

1. **Use `total=False`** — nodes return partial dicts, not the full state
2. **All optional fields use `| None`** — stages may not have run yet
3. **Primitive counters** (like `retry_count`) default to `0` via `.get("field", 0)`
4. **Lists** should use `list[str]` not `List[str]` (Python 3.12+)

### Example: Agentflow State

```python
from typing import TypedDict
from src.models import CriticReport, KnowledgeBase, ResearchNotes, SynthesisDraft

class SwarmState(TypedDict, total=False):
    topic: str                                # input — always present
    research_notes: ResearchNotes | None      # set by researcher
    synthesis_draft: SynthesisDraft | None     # set by synthesizer
    critic_report: CriticReport | None         # set by critic
    knowledge_base: KnowledgeBase | None       # set by writer
    retry_count: int                           # incremented on retry
    critique_history: list[str]                # accumulated critique issues
    run_id: str                                # correlation ID
```

### State Merging Behavior

LangGraph performs **shallow merge** of returned dicts into state:

```python
# Node returns:
{"research_notes": ResearchNotes(...)}

# LangGraph merges into existing state:
state = {**current_state, "research_notes": ResearchNotes(...)}
```

For **list fields** that need appending (like `critique_history`), nodes must read the current list and return the full updated list:

```python
new_history = list(state.get("critique_history", []))
new_history.extend(report.issues)
return {"critique_history": new_history}
```

> **Tip**: Use `Annotated[list[str], operator.add]` in the TypedDict to enable automatic list concatenation, but Agentflow uses manual append for more control.

## Building a StateGraph

### Step 1: Create the Graph

```python
from langgraph.graph import END, START, StateGraph

graph: StateGraph[SwarmState] = StateGraph(SwarmState)
```

### Step 2: Add Nodes

Nodes are async or sync functions that take state and return a partial dict:

```python
async def researcher_node(state: SwarmState) -> dict[str, Any]:
    # Process state, return partial update
    return {"research_notes": ResearchNotes(...)}

graph.add_node("researcher", researcher_node)
```

### Step 3: Add Edges

```python
# Linear: START → researcher → synthesizer → writer → END
graph.add_edge(START, "researcher")
graph.add_edge("researcher", "synthesizer")
graph.add_edge("synthesizer", "writer")
graph.add_edge("writer", END)
```

### Step 4: Conditional Edges

```python
def route_after_critic(state: SwarmState) -> str:
    report = state.get("critic_report")
    if report and report.approved:
        return "writer"
    return "synthesizer"  # retry

graph.add_conditional_edges(
    "critic",
    route_after_critic,
    {"synthesizer": "increment_retry", "writer": "writer"},
)
```

The mapping `{"synthesizer": "increment_retry"}` means: when the function returns `"synthesizer"`, route to `"increment_retry"` node instead.

### Step 5: Compile

```python
compiled = graph.compile()
```

With persistence:
```python
from langgraph.checkpoint.memory import MemorySaver
compiled = graph.compile(checkpointer=MemorySaver())
```

## Invocation

### Single-shot (ainvoke)

```python
initial_state = {
    "topic": "Python asyncio",
    "retry_count": 0,
    "critique_history": [],
    "run_id": "abc123",
}
result: SwarmState = await compiled.ainvoke(initial_state)
kb = result["knowledge_base"]
```

### Streaming (astream)

```python
async for chunk in compiled.astream(initial_state):
    for node_name, partial_state in chunk.items():
        print(f"Node '{node_name}' produced: {partial_state.keys()}")
```

### With Persistence (thread_id)

```python
config = {"configurable": {"thread_id": "user-session-1"}}
result = await compiled.ainvoke(initial_state, config)

# Resume from checkpoint
result2 = await compiled.ainvoke(None, config)  # continues from saved state
```

## Dynamic Graph Construction

Agentflow builds the graph dynamically based on config:

```python
prev_node = START
if researcher_enabled:
    graph.add_node("researcher", _make_researcher_node(agent))
    graph.add_edge(prev_node, "researcher")
    prev_node = "researcher"

if synthesizer_enabled:
    graph.add_node("synthesizer", _make_synthesizer_node(agent))
    graph.add_edge(prev_node, "synthesizer")
    prev_node = "synthesizer"

# Critic only works with synthesizer
if critic_enabled and synthesizer_enabled:
    graph.add_node("critic", _make_critic_node(agent))
    graph.add_conditional_edges("critic", gate, {...})
else:
    graph.add_edge(prev_node, "writer")

graph.add_edge("writer", END)
```

## Graph Visualization

```python
# Get Mermaid diagram
print(compiled.get_graph().draw_mermaid())

# Save as PNG (requires graphviz)
compiled.get_graph().draw_mermaid_png(output_file_path="graph.png")
```

## Best Practices

1. **Keep state flat** — avoid deeply nested objects in TypedDict
2. **Use Pydantic models** for complex data (ResearchNotes, CriticReport) stored in state
3. **Return only changed fields** — nodes should not echo back unchanged state
4. **Use `state.get("field", default)`** — TypedDict with `total=False` means fields may be missing
5. **Separate graph construction from execution** — `build()` returns compiled graph, `Orchestrator` runs it
6. **Log the compiled graph shape** — helps debugging routing issues
