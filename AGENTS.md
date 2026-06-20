# AGENTS.md - Agentflow Agent Guide

Authoritative operating guide for AI agents in this repository. Read this before changing code, configuration, tests, UI, docs, deployment, or generated artifacts.

---

## First Steps For Every Task

1. Read `docs/project-knowledge-base.md`. It is the canonical feature inventory.
2. Inspect the relevant source files before proposing or editing. Do not rely on stale docs when source disagrees.
3. Identify and read the relevant coding skills before editing. See "Mandatory Skill Use".
4. Keep changes scoped to the requested behavior and the surrounding ownership boundary.
5. Update `docs/project-knowledge-base.md` when a change affects features, workflows, APIs, config, agent behavior, tools, skills, persistence, output format, tests, Docker, UI, or video behavior.
6. Keep `AGENTS.md`, `CLAUDE.md`, and `docs/project-knowledge-base.md` aligned when changing agent-facing instructions.

---

## Mandatory Skill Use

Agentflow uses two kinds of skills. Do not conflate them.

### Runtime Skills

Runtime skills are loaded into Agentflow agent prompts by `src/skills/loader.py`.
- Default skill root: `~/.claude/skills`.
- Config key: `skills_dir`.
- Per-agent config: `agents.<name>.skills`.
- `SkillLoader.build_guidance_block()` injects the selected `SKILL.md` files into the agent system prompt.

When adding or modifying domain behavior for a runtime agent, configure and test the relevant `agents.<name>.skills` list rather than hardcoding long domain instructions into agent code.

### Coding Assistant Skills

AI coding assistants working in this repo must read and follow relevant installed skills before editing. The relevant set depends on the work:
- Python/backend/architecture: `python`, `clean-code`, `architecture-designer`, `system-design`, `langchain-fundamentals` when available.
- LangGraph/agent/tool work: `langchain-fundamentals`, `mcp-builder`, `identity-and-access-management`, `observability` when relevant.
- Database/persistence: `database-design`, `postgresql`, `sqlite`, `outbox-pattern` when relevant.
- UI/React: `react`, `typescript`, `frontend-design-principles`, `accessibility`, `web-performance` when relevant.
- Docker/deployment: `docker`, `github-actions`, `kubernetes`, `terraform` when relevant.
- Remotion/video: `remotion-best-practices`, `huashu-design` when relevant.
- OpenSpec changes: use the matching `openspec-*` skill for proposal, apply, verify, sync, archive, or continuation work.

If the user explicitly names a skill, read that skill completely before taking task actions. If a named skill is missing, say so briefly and use the next-best local guidance.

---

## Project Purpose

Agentflow is an async-first, locally run knowledge-base generator. Given a topic, it runs a LangGraph pipeline:

```text
START -> researcher? -> writer -> critic? -> END
                         ^          |
                         | rejected |
                         +----------+
```

The Writer is mandatory. Researcher and Critic are configurable. Critic can route back to Writer when the quality score is below threshold and retry budget remains.

LLM backend is `ChatOllama` by default, or `ChatOpenAI` for OpenAI-compatible providers. Agents must receive `BaseChatModel` instances, never raw HTTP clients.

Generated KB output is written under `./kb/{topic-slug}/`:
- `main.md` contains the full knowledge base.
- `references/{feature-slug}/index.md`, `examples.md`, `api.md`, and `best-practices.md` contain feature-level reference splits.

---

## Repository Map

```text
src/
  cli.py              Typer CLI: generate / configure / list-models / skills
  container.py        DI root: discovers plugins/skills, checkpointer, SkillLoader
  orchestrator.py     graph execution, event emission, KB output writing
  config.py           SwarmConfig, YAML/env loading, AGENTFLOW_ overrides
  llm.py              get_llm(config, agent_overrides=None) only LLM factory
  models.py           ResearchNotes, CriticReport, KnowledgeBase contracts
  registry.py         @register_agent, AgentFactory, plugin discovery
  agents/
    base.py           Agent template method, streaming, tool loop, events
    researcher.py     research notes generation with optional tools
    writer.py         KnowledgeBase JSON parsing and markdown fallback
    critic.py         quality scoring with JSON/regex fallback
  pipeline/
    state.py          SwarmState TypedDict
    builder.py        compiles StateGraph and resolves skills/tools
    nodes.py          node wrappers, timeout/retry, critic routing
  prompts/            Jinja2 agent prompts
  templates/          Markdown output templates
  tools/              web search, codebase analysis, writer, MCP, skill tools
  memory/             LangGraph store provider and memory tools
  database/           SQLAlchemy run state, queue, checkpointer, sessions
  server/             Starlette API, Socket.IO event bridge, queue workers
ui/                   React 19 + Vite + Tailwind v4 visual dashboard
agentflow-presentation/  Remotion 4 Agentflow explainer video
docs/                 architecture, extension docs, project knowledge base
tests/                unit and integration tests
```

Legacy `src/adapters/` remains on disk and is excluded from coverage. Do not build new behavior on it.

---

## Critical Architecture Rules

### LLM Factory

`src/llm.py::get_llm()` is the only place that may instantiate `ChatOllama` or `ChatOpenAI`.
- Called once per agent from `src/pipeline/builder.py`.
- Per-agent overrides come from `AgentConfig`.
- `model.max_retries > 0` wraps the model with LangChain retry.

### Agent Contract

All agents subclass `src.agents.base.Agent` and implement:

```python
def build_chain(self) -> Runnable[dict[str, Any], Any]: ...
def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]: ...
def process_output(self, output: Any, context: AgentContext) -> AgentOutput: ...
```

Do not override `Agent.run()` unless the architecture is intentionally redesigned and tests/docs are updated. `run()` owns lifecycle events, prompt logging, tool loops, streaming, parser handoff, and validation.

### Tool Contract

Tools are `langchain_core.tools.BaseTool` instances registered in `src/tools/registry.py`.
- Built-ins register by import in `discover_tools()`.
- Memory tools register only when `memory.enabled` is true.
- MCP tools register from `mcp_servers`.
- Per-agent tool names are configured in `agents.<name>.tools`.

### Skill Contract

Runtime skill injection belongs in `SkillLoader` and `agents.<name>.skills`. Do not manually paste skill files into prompts or agent classes unless deliberately changing the skill system.

### Critic Contract

Critic uses `StrOutputParser` plus JSON/regex fallback parsing. Do not reintroduce `with_structured_output()` without updating tests, config guidance, and docs.

Critic should keep `reasoning: false` for reasoning-capable Ollama models so machine-readable JSON is not hidden in reasoning content.

### Pipeline State

`SwarmState` is the graph contract. Add fields there when a stage produces new persistent state. Node functions return partial dicts that LangGraph merges into state.

Current important fields include:
- `topic`
- `research_notes`
- `knowledge_base`
- `previous_knowledge_base`  — snapshot of KB before the current writer pass; used by critic for comparison on retry
- `critic_report`
- `critic_retries`
- `writer_feedback`
- `run_id`

### Persistence And Server Runtime

The server uses SQLAlchemy models for run state, agent state, and queue state.
- Default local DB is SQLite.
- Docker uses Postgres/pgvector through `DATABASE_URL`.
- Queue worker concurrency is controlled by `runtime.max_concurrent_runs`.
- Cancelling a run must cancel only that run task, not freeze the queue worker.

### Memory

Memory uses LangGraph stores.
- `memory.backend: memory` uses in-process `InMemoryStore`.
- `memory.backend: postgres` uses `AsyncPostgresStore` with embedding dimensions probed at startup.
- Embeddings are fetched from Ollama or OpenAI according to `provider`.

### UI

The UI is React + Vite + Tailwind v4.
- Socket.IO connects through `/socket.io`.
- API calls must use relative `/api/...` paths.
- Do not hardcode `localhost:4000` in UI source.
- Preserve existing SCSS/Tailwind structure and component patterns.

### Remotion Video

`agentflow-presentation/` renders the `Agentflow` composition.
- Keep animations frame-based with Remotion APIs (`useCurrentFrame`, `interpolate`, `Easing`, `Sequence`).
- Do not use CSS transitions or CSS animations for rendered motion.
- Current timing is five 300-frame scenes at 30 fps: 50 seconds total, 10 seconds per scene.

---

## Configuration Notes

Config search order:

```text
--config flag -> ./agentflow.yaml -> ~/.config/agentflow/config.yaml
```

Env overrides use `AGENTFLOW_` with `__` nesting, for example:

```bash
AGENTFLOW_MODEL__NAME=qwen3.5:9b
AGENTFLOW_OLLAMA__BASE_URL=http://localhost:11434
AGENTFLOW_AGENTS__CRITIC__REASONING=false
AGENTFLOW_MEMORY__BACKEND=postgres
```

Important keys:
- `provider`: `ollama` or `openai`.
- `model.name`, `model.temperature`, `model.num_predict`, `model.num_ctx`, `model.max_retries`.
- `runtime.max_concurrent_calls`, `runtime.max_concurrent_runs`.
- `critic.threshold`, `critic.max_retries`, `critic.on_quality_fail`.
- `memory.enabled`, `memory.backend`, `memory.embedding_model`, `memory.embedding_dims`.
- `mcp_servers`.
- `skills_dir`.
- `agents.<name>.enabled`, `temperature`, `num_predict`, `reasoning`, `system_prompt_append`, `skills`, `tools`.

`agents.writer.enabled` must stay true.

---

## Development Commands

```bash
# Install
pip install -e ".[dev,ui]"

# Python quality
ruff check src tests
ruff format src tests
mypy --strict src
pytest tests/ -v
pytest tests/ --cov=src --cov-fail-under=80

# CLI
agentflow generate "Python asyncio"
agentflow generate "topic" --dry-run
agentflow list-models

# Server and UI
make server
make ui-dev
make cli TOPIC='"Redis caching"'
docker compose up --build

# UI package
cd ui && npm run lint
cd ui && npm run test
cd ui && npm run build

# Remotion video
cd agentflow-presentation && npm run lint
cd agentflow-presentation && npm run dev
cd agentflow-presentation && npx remotion still Agentflow --frame=300 --scale=0.25
```

Run the smallest relevant verification first, then broaden when touching shared contracts.

---

## Testing Patterns

- Async tests use `pytest-asyncio` auto mode; write `async def test_*`.
- Agent tests use `FakeListChatModel` for `StrOutputParser` chains.
- Patch `src.pipeline.builder.get_llm` when testing graph construction.
- For health/mock HTTP tests, `resp.json()` is synchronous; use `MagicMock`, not `AsyncMock`, for response objects.
- `tests/conftest.py` bridges Loguru to `caplog`; CLI logging may remove handlers intentionally.
- UI tests use Vitest and Testing Library.
- Remotion validation can use low-scale `npx remotion still` frame checks.

---

## Adding Or Changing Agents

1. Create or update `src/agents/<name>.py`.
2. Implement the Agent ABC methods; keep `run()` inherited.
3. Register with `@register_agent("<name>")`.
4. Import built-ins in `src/pipeline/builder.py` so decorators fire.
5. Add or update node factories in `src/pipeline/nodes.py`.
6. Wire graph edges in `src/pipeline/builder.py`.
7. Add config in `AgentsConfig` if the stage has named config.
8. Add or update prompt templates in `src/prompts/`.
9. Add focused unit tests under `tests/unit/test_agents/` and pipeline tests if graph behavior changes.
10. Update `docs/project-knowledge-base.md`, `AGENTS.md`, and `CLAUDE.md` if behavior or instructions change.

Third-party agents can declare `agentflow.agents` entry points, but plugin discovery only registers classes. The graph must still explicitly create and connect a node before a plugin agent runs.

---

## Known Pitfalls

| Pitfall | Correct approach |
| --- | --- |
| Instantiating LLM providers outside `llm.py` | Use `get_llm()` only |
| Passing HTTP clients into agents | Pass `BaseChatModel` only |
| Overriding `Agent.run()` for normal agent behavior | Implement the three template methods |
| Assuming Critic uses structured output | It uses text parsing plus JSON/regex fallback |
| Forgetting `critic.reasoning: false` | JSON may be hidden in reasoning content |
| Using old `build_pipeline(cfg, adapter)` signature | Current signature is `build(config, skill_loader=None, checkpointer=None)` |
| Assuming output is `kb/{slug}.md` | Current output is `kb/{slug}/main.md` plus references |
| Hardcoding UI API origin | Use relative `/api/...` paths |
| Building new code on `src/adapters/` | It is legacy and excluded from coverage |
| Editing docs without syncing the knowledge base | Update `docs/project-knowledge-base.md` when behavior/instructions change |
| Model returns placeholder JSON with no features | Switch to a model that follows tool-calling instructions (e.g. `qwen3.5:9b`); `gemma4:12b` often ignores the required tool workflow and outputs minimal JSON, leaving `references/` empty |
| Clearing `critic_report` in writer node output | Do not emit `"critic_report": None` from the writer node — the critic report must remain in state until the critic overwrites it |

---

## OpenSpec

OpenSpec artifacts live under `openspec/`. Use the appropriate `openspec-*` skill when creating, applying, verifying, syncing, continuing, or archiving changes. Do not manually bypass task tracking for active OpenSpec changes unless the user explicitly requests it.
