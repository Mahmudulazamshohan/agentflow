# Architecture

For the full feature inventory and source-of-truth project knowledge base, see [project-knowledge-base.md](project-knowledge-base.md).

## Overview

Agentflow is a single-process, async-first knowledge-base generator. It can run from the CLI or from a Starlette/Socket.IO server, uses LangGraph for orchestration, and writes structured markdown files.

## Pipeline

Current source graph:

```text
START -> researcher? -> writer -> critic? -> END
                         ^          |
                         | rejected |
                         +----------+
```

`researcher` and `critic` are configurable. `writer` is mandatory. When critic rejects a knowledge base and retry budget remains, the graph routes back to writer with critic feedback.

## Key Design Decisions

### LangGraph StateGraph

`src/pipeline/builder.py::build()` compiles a `StateGraph[SwarmState]`. Streaming is exposed through `graph.astream()`, yielding `{node_name: partial_state}` chunks consumed by the CLI and server.

### LLM Factory

`src/llm.py::get_llm(config, agent_overrides=None)` is the only place that constructs `ChatOllama` or `ChatOpenAI`. Agents receive only `BaseChatModel`.

### Agent Template Method

`Agent.run()` owns lifecycle events, streaming, tool loops, parsing handoff, and validation. Agent subclasses implement `build_chain()`, `get_chain_inputs()`, and `process_output()`.

### Agent Registry + Factory

`@register_agent("name")` adds an agent to `AGENT_REGISTRY`. Third-party packages can expose `agentflow.agents` entry points, but the pipeline builder must still wire any stage that should run.

### Critic Quality Gate

The critic scores the completed `KnowledgeBase`. If `score < threshold` and retries remain, writer runs again with `writer_feedback`.

### Configuration

`SwarmConfig` is loaded from YAML plus `AGENTFLOW_` environment overrides. The main config file is `agentflow.yaml`.

### Dependency Injection

`src/container.py::build()` is the composition root. It discovers plugins and skills, initializes the active checkpointer, builds a `SkillLoader`, and returns an `Orchestrator`.

## Module Map

```text
src/
  cli.py             Typer CLI and Rich progress display
  container.py       DI composition root
  orchestrator.py    graph execution, output paths, file writing
  config.py          Pydantic v2 config and YAML/env loading
  models.py          ResearchNotes, CriticReport, KnowledgeBase contracts
  registry.py        agent registry and factory
  llm.py             BaseChatModel factory
  ollama_utils.py    Ollama health, model listing, model resolution
  agents/
    base.py          Agent template method, streaming, tool loop
    researcher.py    research notes generation
    writer.py        KnowledgeBase JSON parsing and markdown fallback
    critic.py        quality scoring with JSON/regex fallback
  pipeline/
    state.py         SwarmState TypedDict
    nodes.py         LangGraph node functions and critic routing
    builder.py       graph compilation
  server/
    server.py        Starlette API and Socket.IO app
    event_bus.py     process-wide async event dispatcher
  database/          SQLAlchemy run state and LangGraph checkpointing
  skills/            project skill discovery and prompt injection
  tools/             built-in, memory, and MCP tool registry
```
