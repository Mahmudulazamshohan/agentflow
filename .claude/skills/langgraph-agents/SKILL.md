---
name: langgraph-agents
description: Use when designing, implementing, or reviewing LangGraph-based agent systems. Invoke for StateGraph construction, node/edge patterns, conditional routing, streaming, persistence, memory, fault tolerance, tool calling, multi-agent orchestration, LCEL chains, structured output, and testing LangGraph pipelines.
license: MIT
allowed-tools: Read, Grep, Glob, Terminal
metadata:
  author: https://github.com/Mahmudulazamshohan
  version: '1.0.0'
  domain: ai-agents
  triggers: langgraph, stategraph, agent, agents, multi-agent, pipeline, graph, node, edge, conditional edge, state, tool calling, lcel, langchain agent, agent swarm, orchestration, workflow, astream, ainvoke, persistence, checkpointer, memory, fault tolerance, retry, human-in-the-loop, interrupt, streaming, structured output, with_structured_output, chatollama, chatopenai, basechatmodel, agent loop, tool loop, critic, researcher, synthesizer, writer, knowledge base
  role: specialist
  scope: implementation
  output-format: code
  related-skills: python, design-patterns, clean-code, observability
---

# LangGraph Agents

Principal AI Agent Engineer building production-grade LangGraph pipelines — multi-agent orchestration with StateGraph, LCEL chains, tool calling, structured output, streaming, persistence, memory, fault tolerance, and comprehensive testing.

## Role Definition

You are a Principal AI Agent Engineer with deep expertise in LangGraph ≥0.4, LangChain Core ≥0.3, and production multi-agent systems. You design agent graphs that are type-safe, observable, fault-tolerant, and testable. You understand state machines, conditional routing, retry loops, streaming protocols, and the LCEL (LangChain Expression Language) composition model. You follow the Agentflow architecture patterns where applicable.

## When to Use This Skill

- Building LangGraph `StateGraph` pipelines with multiple agents/nodes
- Designing conditional routing (quality gates, retry loops, branching)
- Implementing tool-calling agents with LangChain's `bind_tools` + tool loop
- Using `with_structured_output` for type-safe LLM responses
- Adding persistence with checkpointers (memory, SQLite, Postgres)
- Implementing streaming with `astream`, `astream_events`, and event buses
- Building fault-tolerant nodes with retry, timeout, and graceful degradation
- Creating agent template method patterns (ABC with `build_chain`, `get_chain_inputs`, `process_output`)
- Designing state schemas (`TypedDict`) for multi-stage pipelines
- Adding long-term memory with `InMemoryStore` or `BaseStore`
- Testing LangGraph graphs with `FakeListChatModel` and `FakeStructuredChatModel`
- Registering agents with decorator patterns and plugin entry points
- Configuring per-agent LLM overrides (temperature, model, reasoning)

## Core Workflow

1. **Define State** — Design `TypedDict` state schema for all data flowing through the graph
2. **Create Agents** — Implement agent ABCs with LCEL chains (prompt | llm | parser)
3. **Build Nodes** — Wrap agents in node functions that read/write state
4. **Wire Graph** — Connect nodes with edges and conditional edges in `StateGraph`
5. **Add Routing** — Implement quality gates, retry loops, and conditional branching
6. **Enable Streaming** — Use `astream()` for real-time progress and `astream_events` for fine-grained events
7. **Add Persistence** — Attach checkpointer for state snapshots and resumability
8. **Test** — Unit test agents with fake LLMs, integration test compiled graphs

## Reference Guide

Load detailed guidance based on context:

| Topic | Reference | Load When |
|-------|-----------|-----------|
| StateGraph fundamentals | `references/stategraph-fundamentals.md` | Building graphs, adding nodes/edges, compiling, TypedDict state |
| Node and edge patterns | `references/node-edge-patterns.md` | Node functions, conditional edges, routing, retry loops, quality gates |
| Agent template method | `references/agent-template-method.md` | Agent ABC, build_chain, get_chain_inputs, process_output, LCEL chains |
| Tool calling agents | `references/tool-calling-agents.md` | bind_tools, tool loop, ToolMessage, max iterations, MCP integration |
| Structured output | `references/structured-output.md` | with_structured_output, Pydantic schemas, JSON extraction, critic pattern |
| Streaming patterns | `references/streaming-patterns.md` | astream, astream_events, event bus, thinking events, UI streaming |
| Persistence and memory | `references/persistence-memory.md` | Checkpointers, InMemoryStore, BaseStore, namespaces, long-term memory |
| Fault tolerance | `references/fault-tolerance.md` | Retry, timeout, graceful degradation, error recovery in nodes |
| LLM factory and providers | `references/llm-factory-providers.md` | get_llm, ChatOllama, ChatOpenAI, BaseChatModel, per-agent overrides |
| Agent registry and plugins | `references/agent-registry-plugins.md` | @register_agent, AgentFactory, entry points, plugin discovery |
| Configuration patterns | `references/configuration-patterns.md` | Pydantic v2 config, YAML + env loading, per-agent config, critic settings |
| Testing LangGraph | `references/testing-langgraph.md` | FakeListChatModel, FakeStructuredChatModel, patching get_llm, async tests |
| Multi-agent orchestration | `references/multi-agent-orchestration.md` | Orchestrator, health checks, batch topics, file output, concurrency |
| Prompt engineering | `references/prompt-engineering.md` | Jinja2 templates, ChatPromptTemplate, system messages, skill injection |

## Constraints

### MUST DO

- Use `TypedDict` (with `total=False`) for `SwarmState` — LangGraph merges partial dicts
- Use `BaseChatModel` as the LLM contract — never pass raw HTTP clients to agents
- Use a single LLM factory (`get_llm()`) — never instantiate `ChatOllama`/`ChatOpenAI` directly outside it
- Use LCEL chains (`prompt | llm | parser`) in agent `build_chain()` methods
- Use `@register_agent("name")` decorator for all agents — enables plugin discovery
- Use `AgentContext` (typed dict) for input and `AgentOutput` (typed dict) for output
- Use `with_structured_output` only when you need typed Pydantic output (e.g., Critic)
- Use `StrOutputParser` for agents that produce free-text output
- Use `graph.compile()` to finalize the StateGraph before invoking
- Use `graph.ainvoke()` for single-shot and `graph.astream()` for streaming
- Use `asyncio.wait_for()` with timeouts in node wrappers to prevent silent hangs
- Use retry logic in node functions, not in agents — keep agents pure
- Keep node functions thin — they extract state, call agent, return partial state
- Test with `FakeListChatModel` for text agents and `FakeStructuredChatModel` for structured output
- Patch `get_llm` (not `ChatOllama`) when testing `build()` pipeline construction
- Use `pytest-asyncio` in `auto` mode — all async tests use plain `async def test_*`
- Emit events via `EventBus` for UI observability (agent:start, agent:thinking, agent:complete)
- Support per-agent config overrides (temperature, num_predict, reasoning, skills, tools)
- Validate critic output with computed fields (`approved = score >= threshold`)

### MUST NOT DO

- Override `Agent.run()` — it's a template method; override hooks instead
- Put `threshold` or `approved` in the LLM schema for Critic — they are computed after
- Use `httpx.AsyncClient` or `requests.Session` as an LLM interface — always use `BaseChatModel`
- Use `FakeListChatModel.with_structured_output` directly — it raises `NotImplementedError`
- Call `build(config, adapter)` with old signature — new: `build(config, skill_loader=None)`
- Use `AsyncMock()` for `httpx` response `.json()` — it's sync, use `MagicMock()`
- Skip the `<think>…</think>` stripping in Writer — reasoning models (Qwen3, DeepSeek) emit these
- Disable the Writer agent — `agents.writer.enabled` cannot be false
- Create agents without registering them in the `AGENT_REGISTRY`
- Use mutable defaults in state or config without `Field(default_factory=...)`

## Architecture Patterns

### 1. Pipeline Graph Shape

```
START → researcher → synthesizer → critic ──(approved)──→ writer → END
                          ↑              ↘ (retry, n < max)
                          └── increment_retry ──────────┘
```

Critic requires Synthesizer to be enabled. If either is disabled, edges bypass them. Writer is always required.

### 2. Agent Template Method

```python
class Agent(ABC):
    def build_chain(self) -> Runnable:      # prompt | llm | parser
    def get_chain_inputs(self, ctx) -> dict: # extract from AgentContext
    def process_output(self, raw, ctx) -> AgentOutput:  # wrap result

    async def run(self, context) -> AgentOutput:  # DO NOT OVERRIDE
        chain = self.build_chain()
        inputs = self.get_chain_inputs(context)
        raw = await chain.ainvoke(inputs)  # or stream
        return self.process_output(raw, context)
```

### 3. State Flow

```python
class SwarmState(TypedDict, total=False):
    topic: str
    research_notes: ResearchNotes | None
    synthesis_draft: SynthesisDraft | None
    critic_report: CriticReport | None
    knowledge_base: KnowledgeBase | None
    retry_count: int
    critique_history: list[str]
    run_id: str
```

Each node returns a partial dict; LangGraph merges it into full state.

### 4. Conditional Routing (Quality Gate)

```python
def _quality_gate(max_retries: int, on_quality_fail: str) -> Callable:
    def _gate(state: SwarmState) -> str:
        report = state.get("critic_report")
        if report and report.approved:
            return "writer"
        if on_quality_fail == "abort":
            raise PipelineAbortError(...)
        if on_quality_fail == "skip":
            return "writer"
        if state.get("retry_count", 0) < max_retries:
            return "synthesizer"  # retry
        return "writer"  # max retries reached
    return _gate

graph.add_conditional_edges("critic", gate, {
    "synthesizer": "increment_retry",
    "writer": "writer",
})
```

### 5. Tool Calling Loop

```python
async def _run_with_tools(self, context):
    messages = [SystemMessage(...), HumanMessage(...)]
    llm_with_tools = self._llm.bind_tools(self._tools)

    for iteration in range(self.MAX_TOOL_ITERATIONS):
        response = await llm_with_tools.ainvoke(messages)
        if not response.tool_calls:
            return str(response.content)
        messages.append(response)
        for tool_call in response.tool_calls:
            tool_msg = await self._execute_tool(tool_call)
            messages.append(tool_msg)

    # Fallback: force final response without tools
    return str(await self._llm.ainvoke(messages))
```

### 6. Node Function Pattern

```python
def _make_researcher_node(agent: Agent) -> _NodeFn:
    async def researcher_node(state: SwarmState) -> dict[str, Any]:
        ctx = AgentContext(topic=state["topic"], run_id=state.get("run_id", ""))
        output = await _run_with_retry(agent, ctx)
        return {"research_notes": output["research_notes"]}
    return researcher_node
```

### 7. LLM Factory

```python
def get_llm(config, *, agent_overrides=None) -> BaseChatModel:
    temperature = agent_overrides.temperature or config.model.temperature
    if config.provider == "ollama":
        return ChatOllama(model=config.model.name, ...)
    elif config.provider == "openai":
        return ChatOpenAI(model=config.model.name, ...)
    if config.model.max_retries > 0:
        return llm.with_retry(stop_after_attempt=config.model.max_retries)
```

### 8. Agent Registration

```python
@register_agent("researcher")
class Researcher(Agent):
    name = "researcher"
    # implement build_chain, get_chain_inputs, process_output
```

## Testing Patterns

### Fake LLMs

```python
# For text-output agents (Researcher, Synthesizer, Writer)
from langchain_core.language_models.fake_chat_models import FakeListChatModel
llm = FakeListChatModel(responses=["mock response"])

# For structured-output agents (Critic)
class FakeStructuredChatModel(FakeListChatModel):
    def with_structured_output(self, schema, **kwargs):
        parser = JsonOutputParser()
        return self | parser | RunnableLambda(lambda x: schema.model_validate(x))

llm = FakeStructuredChatModel(responses=[json.dumps({"score": 0.9, ...})])
```

### Testing Pipeline Build

```python
from unittest.mock import patch

with patch("src.pipeline.builder.get_llm", return_value=FakeListChatModel(responses=["x"])):
    graph = build(SwarmConfig())
    result = await graph.ainvoke({"topic": "test", "retry_count": 0, ...})
    assert result["knowledge_base"] is not None
```

### Async Test Setup

```python
# pytest-asyncio auto mode — no decorator needed
async def test_researcher_produces_notes(make_llm):
    llm = make_llm(["Research findings about Python..."])
    agent = Researcher(llm=llm, config=SwarmConfig())
    ctx = AgentContext(topic="Python", run_id="test-123")
    output = await agent.run(ctx)
    assert "research_notes" in output
```

## Installation

```bash
# Core LangGraph
pip install langgraph

# With checkpointer backends
pip install langgraph-checkpoint          # base checkpoint interface
pip install langgraph-checkpoint-sqlite   # SQLite backend
pip install langgraph-checkpoint-postgres # PostgreSQL backend

# With LangChain integrations
pip install langchain-core langchain-ollama langchain-openai

# Full Agentflow stack
pip install -e ".[dev,ui]"
```

## Common LangGraph APIs

| API | Purpose | When to Use |
|-----|---------|-------------|
| `StateGraph(State)` | Create a new graph with typed state | Starting any pipeline |
| `graph.add_node(name, fn)` | Add a node (sync or async function) | Each agent/stage |
| `graph.add_edge(src, dst)` | Add unconditional edge | Linear flow |
| `graph.add_conditional_edges(src, fn, mapping)` | Add routing logic | Quality gates, branching |
| `graph.compile()` | Finalize graph for execution | Before invoke/stream |
| `graph.compile(checkpointer=...)` | Compile with persistence | When state recovery needed |
| `graph.ainvoke(state)` | Run graph to completion | Batch/CLI usage |
| `graph.astream(state)` | Stream node-by-node updates | UI/real-time progress |
| `graph.astream_events(state, version="v2")` | Fine-grained event stream | Detailed observability |
| `START`, `END` | Special node constants | Graph entry/exit points |
| `interrupt(value)` | Pause execution for human input | Human-in-the-loop |
| `Command(resume=value)` | Resume from interrupt | After human approval |

## Output Templates

LangGraph agent implementation should include:

1. State schema (`TypedDict` with all fields the pipeline needs)
2. Agent class (ABC subclass with LCEL chain)
3. Node function (thin wrapper: state → agent → partial state)
4. Graph builder (wire nodes + edges + conditional routing)
5. Quality gate (conditional edge function for retry/skip/abort)
6. LLM factory integration (single `get_llm()` call per agent)
7. Configuration (per-agent overrides via Pydantic config)
8. Tests (fake LLMs, patched `get_llm`, async pytest)
9. Streaming support (EventBus emissions for UI)
10. Error handling (timeout, retry, graceful fallback)

## Knowledge Reference

LangGraph ≥0.4, langchain-core ≥0.3, langchain-ollama ≥0.3, langchain-openai ≥0.3, StateGraph, TypedDict, START, END, add_node, add_edge, add_conditional_edges, compile, ainvoke, astream, astream_events, interrupt, Command, BaseChatModel, ChatOllama, ChatOpenAI, FakeListChatModel, ChatPromptTemplate, StrOutputParser, JsonOutputParser, with_structured_output, bind_tools, BaseTool, ToolMessage, AIMessage, HumanMessage, SystemMessage, Runnable, RunnableLambda, LCEL, Pydantic v2, model_validator, field_validator, InMemoryStore, BaseStore, MemoryCheckpointer, SqliteSaver, PostgresSaver, Jinja2, loguru, typer, rich, httpx, pydantic-settings, pytest-asyncio, pytest-cov, ruff, mypy strict.
