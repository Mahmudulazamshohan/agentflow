## Context

Greenfield Python 3.12 package `agentflow` runs entirely on local Ollama via the `langchain-ollama` integration. Target hardware: developer workstations (Apple Silicon / NVIDIA) with Ollama daemon listening on `http://localhost:11434`. Default model `qwen3:27b` chosen for quality/latency balance on 32GB+ machines; smaller models (`llama3.2:3b`, `qwen2.5:7b`) selectable via config for low-RAM hosts. No external API calls, no data egress. Existing Claude Code skills under `~/.claude/skills/` (clean-code, python, etc.) are valuable domain knowledge already curated by the user — the design reuses them by injecting their content into agent `ChatPromptTemplate` system messages rather than re-authoring guidance.

Stakeholders: solo developer producing markdown KBs offline; reproducibility and config-driven model swap matter more than throughput. All LLM calls go through `BaseChatModel` from `langchain-core` so the codebase is provider-agnostic.

## Goals / Non-Goals

**Goals:**
- Produce structured markdown KB files (Overview, Key Concepts, Examples, Best Practices, References, Summary) for arbitrary user-supplied topics.
- Configurable provider via YAML / `--model` CLI flag without code changes; default `qwen3:27b` on Ollama.
- LangGraph `StateGraph` pipeline with LCEL chains; clean conditional routing.
- Skill-informed `ChatPromptTemplate` system messages; auto-load relevant `~/.claude/skills/*/SKILL.md`.
- Critic-driven regeneration loop with configurable quality threshold + max retries.
- Pydantic v2 type-safe contracts; ≥80% pytest coverage; Ruff + MyPy strict.

**Non-Goals:**
- No distributed swarm (single-process only).
- No Ollama daemon management — assume user runs `ollama serve` and `ollama pull <model>` themselves.
- No web UI; CLI only.
- No persistence layer (no DB, no vector store) — KB output is the artifact.
- Not a chat product — single-shot topic → markdown.

## Decisions

### D1: `langchain-ollama` `ChatOllama` as the Ollama backend
Use `ChatOllama` from `langchain-ollama` (backed by Ollama's native `/api/chat`) rather than a custom `httpx` adapter over `/api/generate`.
- **Why**: LangChain's LCEL interface (`ainvoke`, `astream`, `with_structured_output`, `with_retry`) eliminates hundreds of lines of bespoke streaming/retry/parsing code. The `langchain-ollama` package is maintained by the LangChain team and tracks Ollama API changes. Swapping providers becomes a one-line `LLMFactory` change.
- **Retained httpx usage**: A thin `src/ollama_utils.py` still calls `GET /api/tags` via `httpx.AsyncClient` for health-check and model listing, since `ChatOllama` does not expose those endpoints.
- **Alternatives**: Custom `httpx` adapter (rejected: reimplements what LangChain provides); `ollama` Python SDK (rejected: not LCEL-compatible, separate abstraction layer).

### D2: LangGraph `StateGraph` as pipeline executor
Each agent is a LangGraph node function `async def researcher_node(state: SwarmState) -> SwarmState`; routing uses `add_edge` and `add_conditional_edges`. Shared state flows through `SwarmState` TypedDict.

```python
class SwarmState(TypedDict):
    topic: str
    research_notes: ResearchNotes | None
    synthesis_draft: SynthesisDraft | None
    critic_report: CriticReport | None
    knowledge_base: str | None
    retry_count: int
    critique_history: list[str]
```

Graph topology:
```
START → researcher → synthesizer → critic →(approved)→ writer → END
                          ↑                →(retry)  ↗
                          └──────────────────────────┘
```
Conditional edge function `_quality_gate` reads `critic_report.approved` and `retry_count` vs `max_retries`; routes to `synthesizer` on retry (incrementing count, appending issues) or `writer` on pass/ceiling.

- **Why**: LangGraph handles state threading, conditional branching, streaming, and checkpointing. No custom cycle detection or retry logic in orchestrator code.

### D3: LCEL chains — `ChatPromptTemplate | BaseChatModel | Parser`
Each agent builds an LCEL chain:
- Researcher / Synthesizer: `prompt | llm | StrOutputParser()`
- Critic: `prompt | llm.with_structured_output(CriticReport)`
- Writer: `prompt | llm | StrOutputParser()` then Jinja2 render

`with_structured_output` uses Ollama's JSON schema mode (available since Ollama 0.5+) for reliable Pydantic binding.
- **Why**: Eliminates manual JSON extraction/regex. `with_structured_output` returns a `CriticReport` directly; Pydantic enforces all field constraints.
- **Alternatives**: `JsonOutputParser` + regex fallback (rejected: fragile); `PydanticOutputParser` (rejected: prompt-injection-based, unreliable with smaller models).

### D4: `BaseChatModel` as the shared LLM contract
All agents, nodes, and tests depend only on `langchain_core.language_models.chat_models.BaseChatModel`. `LLMFactory.from_config(config) -> BaseChatModel` in `src/llm.py` returns the concrete instance.

```python
def get_llm(config: SwarmConfig, *, agent_overrides: AgentConfig | None = None) -> BaseChatModel:
    temperature = agent_overrides.temperature if agent_overrides else config.model.temperature
    if config.provider == "ollama":
        llm = ChatOllama(model=config.model.name, base_url=config.ollama.base_url, temperature=temperature)
    elif config.provider == "openai":
        llm = ChatOpenAI(model=config.model.name, api_key=config.openai.api_key, temperature=temperature)
    else:
        raise ValueError(f"Unknown provider: {config.provider!r}. Supported: ollama, openai")
    if config.model.max_retries > 0:
        return llm.with_retry(stop_after_attempt=config.model.max_retries)
    return llm
```

- **Why**: Agents are fully provider-agnostic. Tests inject `FakeListChatModel` (from `langchain-core`) without any httpx mocking — zero network calls in unit tests.

### D5: Pydantic v2 for all contracts
`SwarmConfig`, `AgentMessage`, `KnowledgeSection`, `CriticReport` are all `BaseModel`s.
- **Why**: Rust-core validation is fast; settings via `pydantic-settings` for env-var binding (`AGENTFLOW_*`); Pydantic catches config drift early.

### D6: Skill injection via `SkillLoader` into `ChatPromptTemplate`
Scan `~/.claude/skills/**/SKILL.md`; load by name list per-agent in config (e.g. `Writer` loads `clean-code` + `python`). Concatenate skill body into the `ChatPromptTemplate` system message under a `## Project Guidance` header before chain compilation.
- **Why**: Reuses curated guidance, improves consistency, no manual prompt upkeep.
- **Degradation**: Missing skill → log warning, continue without it.

### D7: Critic loop with quality threshold
Critic returns `CriticReport(score, issues, approved, rationale)` via `with_structured_output`. LangGraph `_quality_gate` routes: if `not approved and retry_count < max_retries` → back to synthesizer (incrementing count, appending issues); else → writer.
- **Why**: Bounded improvement loop; deterministic stopping; transparent in logs.

### D8: Standardized output template (Writer-enforced)
Writer prompt mandates fixed section order: Overview, Key Concepts, Examples, Best Practices, References, Summary, plus YAML frontmatter (`title`, `topic`, `generated_at`, `model`, `swarm_version`). Writer uses Jinja2 template `src/templates/knowledge_base.md.j2`.

### D9: Typer + Rich for CLI
`generate <topic>...`, `list-models`, `configure`, `--dry-run`, `--model`, `--output-dir`, `--verbose`.
- **Why**: Typer gives free `--help`, type-coerced args, shell completion; Rich gives progress bars + streaming agent output.

### D10: Agent Registry + Factory pattern
Agents register via `@register_agent("researcher")` into `AGENT_REGISTRY: dict[str, type[Agent]]`. `AgentFactory.build(name, llm, config)` instantiates by name. Agents are also discoverable via Python entry points group `agentflow.agents`.
- **Why**: Add new agents without touching orchestrator.

### D11: Agent ABC with template method
`Agent` ABC defines `async def run(context: AgentContext) -> AgentOutput`. Subclasses override `build_prompt` and optionally `validate_output`. Base class handles: skill injection into `ChatPromptTemplate`, chain construction (`prompt | llm` or `prompt | llm.with_structured_output(...)`), logging, output validation.
- **Why**: ~30 lines to add a new agent; cross-cutting concerns never duplicated.

### D12: Dependency injection via constructor params
No global singletons. `Orchestrator(llm_factory, registry, pipeline_spec, config, skill_loader)`. `Container.build(config)` wires the default composition; tests substitute fakes per-arg.
- **Why**: Testability + swap-ability. No import-time side effects.

### D13: Configuration-driven everything
Every behavioral knob lives in `SwarmConfig`: provider, model name, per-agent overrides, pipeline stages, retries, timeouts, output template sections, skill mappings, log level.

### D14: Output template as data, not code
Writer's six-section markdown is `src/templates/knowledge_base.md.j2` (Jinja2). Operator can ship a different template and switch via `output.template`.

### D15: Flat `src/` layout
```
agentflow/
├── pyproject.toml
├── src/
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py            # Pydantic SwarmConfig
│   ├── container.py         # DI wiring
│   ├── registry.py          # AGENT_REGISTRY + @register_agent
│   ├── llm.py               # get_llm(config) -> BaseChatModel  ← replaces adapters/
│   ├── ollama_utils.py      # health_check, list_models via httpx
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base.py          # Agent ABC (uses BaseChatModel)
│   │   ├── researcher.py
│   │   ├── synthesizer.py
│   │   ├── critic.py        # uses with_structured_output(CriticReport)
│   │   └── writer.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── state.py         # SwarmState TypedDict
│   │   ├── nodes.py         # researcher_node, synthesizer_node, critic_node, writer_node
│   │   ├── builder.py       # PipelineBuilder → CompiledGraph
│   │   └── default_spec.yaml
│   ├── orchestrator.py
│   ├── skills.py
│   ├── templates/
│   │   └── knowledge_base.md.j2
│   ├── prompts/             # Per-agent Jinja2 prompt templates
│   └── models.py            # AgentMessage, ResearchNotes, SynthesisDraft, CriticReport, KnowledgeBase
└── tests/
    ├── unit/
    ├── integration/
    └── fixtures/
```

## Risks / Trade-offs

- **[Ollama daemon unreachable]** → `ollama_health_check()` in `src/ollama_utils.py` at startup; fail fast with actionable error.
- **[Model not pulled]** → `list-models` precheck; `generate` errors with `ollama pull <model>` hint on ChatOllama connection failure.
- **[Long inference on 27B model]** → `async for chunk in chain.astream(inputs)` streams tokens to terminal via Rich live display.
- **[with_structured_output unreliable on small models]** → `swarm.critic.parse_retries` controls how many times the critic node is retried on validation failure. For small models, set `provider=ollama` and use a model ≥7B.
- **[Context window overflow]** → Token budgeting in pipeline nodes: cap researcher output at `config.model.num_ctx // (n_agents + 1)`.
- **[Quality variance run-to-run]** → Critic regeneration loop; low `temperature` (default `0.2`) for Critic/Writer.
- **[Skill directory missing]** → `SkillLoader.load()` returns empty list, logs WARNING; agents fall back to baseline prompt.
- **[Slow tests blocked on Ollama]** → Unit tests use `FakeListChatModel` injected directly; no httpx mocking needed. Integration tests gated by `OLLAMA_AVAILABLE=1` env var.

## Migration Plan

Greenfield — no migration. Rollback = `rm -rf agentflow/` or `pip uninstall agentflow`. Generated KB files are inert markdown and survive uninstall.

## Open Questions

- Should we persist Critic reports alongside KB output for audit (`<topic>.critic.json`)? Lean yes — small cost, valuable for tuning thresholds. Defer to first usage feedback.
- Should `list-models` filter to models with ≥ some context window? Defer until a user hits the limit.
