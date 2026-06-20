# CLAUDE.md - Claude Code Guide For Agentflow

Use this file as the fast Claude Code entry point. `AGENTS.md` remains the full authoritative guide for all agents.

## Required Startup Context

Before making changes:
1. Read `docs/project-knowledge-base.md`.
2. Read `AGENTS.md`.
3. Inspect the relevant source files and tests.
4. Read every relevant installed skill before editing. If the user names a skill, read that skill first.

After changes:
- Update `docs/project-knowledge-base.md` if behavior, workflow, API, config, tools, skills, persistence, output, tests, Docker, UI, or video behavior changed.
- Keep `AGENTS.md`, `CLAUDE.md`, and `docs/project-knowledge-base.md` aligned when changing agent instructions.

## Mandatory Skills

Claude Code must use relevant workspace/system skills for the work being done:
- Backend/Python: `python`, `clean-code`, `architecture-designer`, `system-design`.
- Agent/LangGraph/tools: `langchain-fundamentals`, `mcp-builder`, `observability` when relevant.
- Database/memory/persistence: `database-design`, `postgresql`, `sqlite`.
- UI/React/TypeScript: `react`, `typescript`, `frontend-design-principles`, `accessibility`, `web-performance`.
- Docker/deployment: `docker`, `github-actions`, `kubernetes`, `terraform` when relevant.
- Remotion/video/design: `remotion-best-practices`, `huashu-design`.
- OpenSpec: use the matching `openspec-*` skill for spec-driven work.

Runtime skills are separate. Agentflow injects them through `SkillLoader` from `skills_dir` and `agents.<name>.skills`; do not hardcode runtime skill contents into agent classes.

## Current Architecture Snapshot

Agentflow is an async-first local knowledge-base generator. The active graph is:

```text
START -> researcher? -> writer -> critic? -> END
                         ^          |
                         | rejected |
                         +----------+
```

The Writer is mandatory. Researcher and Critic are configurable. Critic routes back to Writer when score is below threshold and retry budget remains.

Output layout is directory-based:
- `kb/{topic-slug}/main.md`
- `kb/{topic-slug}/references/{feature-slug}/index.md`
- `kb/{topic-slug}/references/{feature-slug}/examples.md`
- `kb/{topic-slug}/references/{feature-slug}/api.md`
- `kb/{topic-slug}/references/{feature-slug}/best-practices.md`

## Key Invariants

- `src/llm.py::get_llm()` is the only LLM factory.
- Agents receive `BaseChatModel`, never raw HTTP clients.
- Agent subclasses implement `build_chain()`, `get_chain_inputs()`, and `process_output()`; do not override `Agent.run()` for ordinary behavior.
- Critic uses `StrOutputParser` plus JSON/regex fallback, not `with_structured_output()`.
- Keep `agents.critic.reasoning: false` for reasoning-capable Ollama models that need parseable JSON.
- Tool names are resolved from `src/tools/registry.py`; unknown configured tools should fail clearly.
- Runtime skills flow through `SkillLoader`; coding assistant skills are read by the assistant before edits.
- UI API calls use relative `/api/...`; do not hardcode `localhost:4000`.
- Remotion motion must be frame-based; avoid CSS transitions/animations in rendered video scenes.
- Legacy `src/adapters/` is unused and excluded from coverage.

## High-Value Files

```text
src/config.py              SwarmConfig, env/YAML loading
src/container.py           DI root: plugins, skills, checkpointer, orchestrator
src/orchestrator.py        graph execution and KB file output
src/llm.py                 ChatOllama/ChatOpenAI creation
src/agents/base.py         Agent lifecycle, streaming, tool loop, events
src/pipeline/builder.py    StateGraph construction, skill/tool resolution
src/pipeline/nodes.py      node wrappers, timeout/retry, critic routing
src/tools/registry.py      built-in, memory, and MCP tool discovery
src/memory/provider.py     InMemoryStore/PostgresStore setup
src/server/server.py       Starlette API, Socket.IO, queue worker
ui/src/store/              frontend state and socket listeners
agentflow-presentation/src/ Remotion composition
docs/project-knowledge-base.md canonical feature inventory
```

## Commands

```bash
# Install
pip install -e ".[dev,ui]"

# Python quality
ruff check src tests
ruff format src tests
mypy --strict src
pytest tests/ -v
pytest tests/ --cov=src --cov-fail-under=80

# CLI and server
agentflow generate "Python asyncio"
agentflow generate "topic" --dry-run
make server
make cli TOPIC='"Redis caching"'

# UI
cd ui && npm run lint
cd ui && npm run test
cd ui && npm run build

# Docker
docker compose up --build

# Remotion
cd agentflow-presentation && npm run lint
cd agentflow-presentation && npm run dev
cd agentflow-presentation && npx remotion still Agentflow --frame=300 --scale=0.25
```

## Config Reminders

Config search order:

```text
--config flag -> ./agentflow.yaml -> ~/.config/agentflow/config.yaml
```

Env overrides use `AGENTFLOW_` and `__` nesting:

```bash
AGENTFLOW_MODEL__NAME=qwen3.5:9b
AGENTFLOW_OLLAMA__BASE_URL=http://localhost:11434
AGENTFLOW_AGENTS__CRITIC__REASONING=false
AGENTFLOW_MEMORY__BACKEND=postgres
```

Important config areas:
- `provider`: `ollama` or `openai`.
- `model`: model name, temperature, token/context settings, retry wrapper.
- `runtime`: LLM call concurrency and server queue worker concurrency.
- `critic`: threshold, max retries, fail behavior.
- `memory`: enabled flag, backend, embedding model.
- `mcp_servers`: stdio/http/sse tool discovery.
- `skills_dir` and `agents.<name>.skills`.
- `agents.<name>.tools`.

## Common Pitfalls

| Pitfall | Fix |
| --- | --- |
| Assuming output is `kb/{slug}.md` | Use `kb/{slug}/main.md` and references subfolders |
| Adding a provider outside `llm.py` | Add it in `get_llm()` and keep `BaseChatModel` |
| Treating plugin registration as execution | Wire a graph node before a plugin agent can run |
| Forgetting docs sync | Update the knowledge base and aligned agent guides |
| Using direct UI URLs | Use relative API/socket paths |
| Running broad tests first | Start with focused tests, then broaden for shared contracts |
