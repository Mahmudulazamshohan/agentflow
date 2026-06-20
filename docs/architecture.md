# Agentflow — Architecture

> Last updated: 2026-06-20. For the full feature inventory see [project-knowledge-base.md](project-knowledge-base.md).

---

## System Overview

Single-purpose system: **topic in → structured knowledge base out.**

Three execution modes share the same core pipeline:

| Mode | Entry point |
|---|---|
| CLI | `agentflow generate "topic"` |
| Server + Queue | `POST /api/generate` → background worker |
| UI | Visual dashboard over the server API + Socket.IO |

---

## Layer Map

```
┌─────────────────────────────────────────────────────────┐
│  Interfaces                                             │
│  CLI (Typer)    HTTP REST    Socket.IO    Remotion      │
├─────────────────────────────────────────────────────────┤
│  Server Layer  (Starlette + python-socketio)            │
│  Queue workers · Run state DB · Event broadcast        │
├─────────────────────────────────────────────────────────┤
│  Orchestrator                                           │
│  stream_topic() · _write_kb() · FileConflictError      │
├─────────────────────────────────────────────────────────┤
│  LangGraph Pipeline                                     │
│  START → researcher? → writer → critic? → END          │
├──────────────────┬──────────────────────────────────────┤
│  Agents          │  Memory                             │
│  Researcher      │  InMemoryStore / AsyncPostgresStore  │
│  Writer          │  pgvector embeddings (prod)         │
│  Critic          │  namespace: ("research",)           │
├──────────────────┤                                     │
│  Tools           │                                     │
│  web_search      │                                     │
│  fetch_url*      │                                     │
│  codebase tools  │                                     │
│  writer_tools    │                                     │
│  mcp_provider    │                                     │
├──────────────────┴──────────────────────────────────────┤
│  Infrastructure                                         │
│  SQLAlchemy (SQLite/Postgres) · LangGraph checkpointer │
│  EventBus singleton · SkillLoader · AgentRegistry      │
└─────────────────────────────────────────────────────────┘
```

---

## Core Data Flow

```
topic
  │
  ▼
Orchestrator.stream_topic()
  │   spawns LangGraph graph.astream()
  ▼
[researcher node]
  │  fetch_url(topic) if URL, else web_search
  │  save_memory(key="feature:<name>", namespace="research")
  │  → ResearchNotes { content, sections{feature:*} }
  ▼
[writer node]
  │  recall_memory per feature
  │  check_section_depth / check_feature_depth (tools)
  │  verify_knowledge_base_json (tool)
  │  → KnowledgeBase { title, slug, sections[6], features[] }
  ▼
[critic node]  (if enabled)
  │  score 0–1 against threshold
  │  approved=False + retries remain → route back to writer
  │  → CriticReport { score, approved, feedback }
  ▼
Orchestrator._write_kb()
  │  kb/{slug}/main.md
  │  kb/{slug}/references/{feature-slug}/*.md
  ▼
__done__ event → UI update
```

---

## Pipeline Graph

Built in `src/pipeline/builder.py` (~70 lines). Conditional edges handle the critic retry loop:

```
START → researcher? → writer → critic? → END
                        ↑         │
                        └─────────┘
                    score < threshold
                    AND retries remain
```

- **Researcher** — optional, enabled via `agents.researcher.enabled`
- **Writer** — mandatory, always present
- **Critic** — optional, enabled via `agents.critic.enabled`

Adding a new pipeline stage = one `add_node()` + one `add_edge()` in `builder.py`.

---

## Agent Architecture (Template Method)

`src/agents/base.py::Agent` is abstract. Subclasses implement three methods only — **never override `run()`**:

```
Agent.run()
 ├── build_chain()           → Runnable (prompt | llm | parser)
 ├── get_chain_inputs()      → dict fed to chain
 ├── Tool loop (max N iters)
 │    ├── invoke chain
 │    ├── detect tool calls in response
 │    ├── execute tools (cache + 16k truncation)
 │    └── append tool results, re-invoke
 ├── process_output()        → AgentOutput
 └── _write_logs()           → logs/{timestamp}_{topic}_{model}_{run_id}/
```

### Tool Execution Safeguards

| Safeguard | Detail |
|---|---|
| Result truncation | Every tool result capped at 16 000 chars before re-feeding model |
| Result caching | Idempotent tools cached 300s, 128 entries max. Error results never cached |
| Iteration cap | `max_tool_iterations` per agent (config). Forces final response when reached |
| Tool name resolution | All tool names resolve from `src/tools/registry.py` — unknown names fail at startup |

### Agents

| Agent | Key behaviour |
|---|---|
| **Researcher** | Phase 0: fetches URL directly if topic is a URL. Phase 1: investigates each feature, saves to memory. |
| **Writer** | Recalls memory per feature, validates sections/features via tools, emits JSON → `KnowledgeBase` |
| **Critic** | Scores 0–1, routes back to Writer if below threshold and retry budget remains |

---

## Server & Queue Architecture

`src/server/server.py` — Starlette ASGI app with embedded Socket.IO bridge.

```
Starlette ASGI
  ├── Socket.IO (python-socketio)
  │    events: connect, disconnect, join_run, leave_run, generate
  ├── REST API
  │    POST   /api/generate              queue a run
  │    GET    /api/runs/{id}             poll run status
  │    GET    /api/runs                  list all runs
  │    DELETE /api/runs/{id}             cancel + delete
  │    POST   /api/runs/{id}/stop        cancel active run
  │    GET    /api/models                Ollama model list
  │    GET    /api/kb                    list KB output files
  │    GET    /api/kb/{slug}             read KB file content
  ├── Queue workers (asyncio tasks)
  │    _claim_next_queued_run()          pessimistic lock via DB
  │    _run_pipeline_bg()               calls Orchestrator.stream_topic()
  └── Lifespan
       init_db()                         DB schema (create_all + ALTER migrations)
       lifespan_memory_store()           memory store singleton
       get_checkpointer()               checkpointer singleton
       _enqueue_existing_pending_runs()  crash recovery
```

### Run Lifecycle

```
queued → running → completed
                 → failed
                 → cancelled
```

`RunQueue` tracks position and worker ownership (pessimistic claim). `AgentState` rows record per-agent status, tools used, and thinking content. On server restart, `_enqueue_existing_pending_runs()` requeues any `queued`/`running` rows.

---

## Persistence Stack

Three independent persistence layers sharing the same `DATABASE_URL`:

| Layer | Store | Tables / Backend | Purpose |
|---|---|---|---|
| Run state | SQLAlchemy async | `runs`, `run_queue`, `agent_states` | API status, UI, crash recovery |
| LangGraph checkpoint | `MemorySaver` / `AsyncPostgresSaver` | `checkpoints` table | Graph state per thread (run_id) |
| Agent memory | `InMemoryStore` / `AsyncPostgresStore` | pgvector | Cross-agent research memory, semantic search |

Memory store lifecycle managed by `lifespan_memory_store()` in server startup. Outside that context (tests, CLI), `get_memory_store()` creates an ephemeral `InMemoryStore`.

---

## Event System

```
Agent.run()
    │  EventBus.emit("agent:thinking" | "agent:start" | ...)
    ▼
EventBus (process-wide singleton, fire-and-forget asyncio tasks)
    │
    └── server.py listener → _broadcast()
            │
            └── sio.emit(event, data, room=run_id)
                    │
                    └── UI pipeline-context reducer
                          AGENT_START, AGENT_THINKING,
                          AGENT_COMPLETE, PIPELINE_COMPLETE
```

`EventBus` is a singleton. Events flow from pipeline background tasks through Socket.IO rooms to the React state reducer.

---

## Configuration

Three-layer merge, lowest to highest priority:

```
Pydantic defaults
    ↓ deep merge
YAML file  (./agentflow.yaml  or  ~/.config/agentflow/config.yaml)
    ↓ deep merge
AGENTFLOW_* env vars  (__  for nesting, e.g. AGENTFLOW_MODEL__NAME)
```

`SwarmConfig` is passed into every agent. Fields may be mutated per-run (`config.output.force`, `config.model.name`).

### Key Config Sections

| Section | Controls |
|---|---|
| `provider` | `ollama` or `openai` |
| `model` | name, temperature, num_predict, num_ctx |
| `agents.<name>` | enabled, temperature, tools, skills, max_tool_iterations |
| `critic` | threshold, max_retries, on_quality_fail |
| `memory` | backend, embedding_model, embedding_dims |
| `output` | dir, force, template |
| `mcp_servers` | stdio/http/sse external tool servers |
| `skills_dir` | root path for runtime skill files |

---

## Frontend Architecture

React 19 + Vite + Tailwind v4. State via React Context + `useReducer` — no external state library.

```
pipeline-context.tsx          single source of truth
  runs: Record<run_id, PipelineRun>
  connectionStatus: connected | reconnecting | disconnected
  activeRunId: string | null

Socket.IO events  →  dispatch(action)  →  reducer  →  re-render
React Query       →  list runs, stop/delete, list models, KB files

Pages
  DashboardPage       run list, stats, NewRunDialog
  FlowGraphPage       React Flow graph + sidebar + DetailPanel + Rerun button
  KnowledgeBasePage   KB file browser + markdown renderer
  SettingsPage        model config
```

Run state persisted to `localStorage` for page-refresh survival. Socket.IO rooms (`join_run`) scope real-time events to the active run.

---

## Key Invariants

| Invariant | Location |
|---|---|
| `get_llm()` is the only LLM factory | `src/llm.py` |
| Agents receive `BaseChatModel`, never raw HTTP | `src/agents/base.py` |
| Writer is always mandatory | `SwarmConfig.writer_must_be_enabled` validator |
| Critic uses `StrOutputParser` + JSON/regex fallback | `src/agents/critic.py` |
| Tool names resolve from registry at startup | `src/tools/registry.py::resolve_tools()` |
| UI API calls use relative `/api/...` paths | `ui/src/lib/api-client.ts` |
| KB slug chosen by Writer LLM from title | `src/models.py::KnowledgeBase._derive_slug()` |

---

## Plugin System

Third-party agents registered via Python entry points:

```toml
# pyproject.toml of plugin package
[project.entry-points."agentflow.agents"]
my-agent = "my_package.agents:MyAgent"
```

`discover_plugins()` in `src/registry.py` loads all `agentflow.agents` entry points at startup. No core changes required.

---

## Output Layout

```
kb/
└── {writer-chosen-slug}/
    ├── main.md                          # full KB — YAML frontmatter + JSON-LD metadata
    └── references/
        └── {feature-slug}/
            ├── index.md                 # overview, internals, use cases
            ├── examples.md              # annotated code examples
            ├── api.md                   # API reference + configuration
            └── best-practices.md        # <best-practice> and <gotcha> tagged blocks
```

`output.force = false` prevents overwriting existing `main.md`. Pass `force: true` in API body or config to overwrite.

---

## Known Weaknesses

| Area | Issue |
|---|---|
| `server.py` size | 858 lines, 34 functions — queue, HTTP, Socket.IO, lifespan all in one file |
| Config mutation | `_run_pipeline_bg` mutates config per run — concurrent runs could interfere |
| Memory store fallback | `get_memory_store()` silently creates ephemeral `InMemoryStore` outside lifespan |
| Writer placeholder fallback | LLM can skip tool calls → stub output → 0 features → empty `references/` |
| `src/adapters/` | Dead code on disk, excluded from coverage |
| No API rate limiting | `/api/generate` unbounded — queue position is the only backpressure |
| Log path | `Path("logs")` relative to server CWD — no logs if CWD differs from project root |
| EventBus cleanup | No TTL on listeners — accumulate if `off()` not called |

---

## Strengths

| Strength | Why it matters |
|---|---|
| Clean pipeline abstraction | New stage = 2 lines in `builder.py` |
| Tool caching + truncation | Robust against repeated tool calls or oversized responses |
| Crash recovery | `_enqueue_existing_pending_runs()` resumes queued runs after restart |
| Strict LLM factory | Swapping provider = one file change |
| URL-aware slugging | `src/slug.py` handles URL topics; Writer controls final folder name |
| Plugin system | Third-party agents via entry points — no core changes |
| RAG-optimised output | Contextualized headers, JSON-LD, `<glossary>`, `<best-practice>` semantic blocks |
