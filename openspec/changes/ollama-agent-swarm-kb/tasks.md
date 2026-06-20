## 1. Project scaffold

- [x] 1.1 Create flat src/ layout: `pyproject.toml`, `src/__init__.py`, `tests/{unit,integration}/`
- [x] 1.2 Pin Python `>=3.12`; declare deps: `langchain-ollama>=0.3`, `langchain-core>=0.3`, `langgraph>=0.4`, `langchain-openai>=0.3`, `httpx>=0.28` (health-check + model-listing only), `pydantic>=2.10`, `pydantic-settings`, `pyyaml>=6.0`, `typer>=0.15`, `rich`, `loguru>=0.7`, `jinja2`
- [x] 1.3 Dev deps: `pytest>=8.4`, `pytest-asyncio`, `pytest-cov`, `ruff>=0.9`, `mypy>=1.13`
- [x] 1.4 Configure Ruff (line 100, py312, double quotes) and MyPy strict in `pyproject.toml`
- [x] 1.5 Register console script `agentflow = "src.cli:app"` (single-package src layout)
- [x] 1.6 Add `Makefile` targets: `install`, `format`, `lint`, `typecheck`, `test`, `check`
- [x] 1.7 Add `pre-commit` config running Ruff format + check + MyPy

## 2. Configuration (`swarm-config`)

- [x] 2.1 Implement `SwarmConfig` Pydantic v2 model in `src/config.py` with nested `OllamaConfig`, `OpenAIConfig`, `ModelConfig`, `RuntimeConfig`, `CriticConfig`, `OutputConfig`, `AgentConfig`; top-level `provider: Literal["ollama", "openai"] = "ollama"`
- [x] 2.2 Default `model.name = "qwen3:27b"`, `ollama.base_url = "http://localhost:11434"`, `critic.threshold=0.75`, `critic.max_retries=2`, `runtime.max_concurrent_calls=1`, `model.temperature=0.3`
- [x] 2.3 Implement YAML loader with discovery order: `--config` → `./agentflow.yaml` → `~/.config/agentflow/config.yaml`
- [x] 2.4 Wire `pydantic-settings` `BaseSettings` for `AGENTFLOW_*` env-var overrides with `__` nesting
- [x] 2.5 Reject `agents.writer.enabled=false` and unknown `provider` values at validation time with clear errors
- [x] 2.6 Unit tests: defaults, file load, env override, invalid values, disabled-Writer rejection, unknown provider rejection

## 3. LLM factory and Ollama utilities (`ollama-adapter`)

- [x] 3.1 Implement `get_llm(config: SwarmConfig, *, agent_overrides: AgentConfig | None = None) -> BaseChatModel` in `src/llm.py`
  - `"ollama"` → `ChatOllama(model=..., base_url=..., temperature=..., num_predict=...)`
  - `"openai"` → `ChatOpenAI(model=..., api_key=..., base_url=..., temperature=...)`
  - Wrap with `.with_retry(stop_after_attempt=N)` when `config.model.max_retries > 0`
- [x] 3.2 Implement `src/ollama_utils.py` with `async def ollama_health_check(base_url, timeout=5.0) -> bool` via `httpx.AsyncClient GET /api/tags`
- [x] 3.3 Implement `async def ollama_list_models(base_url) -> list[ModelInfo]` in `src/ollama_utils.py` parsing `/api/tags`; define `ModelInfo(name, size_bytes, modified_at)` Pydantic model
- [x] 3.4 Unit tests for `get_llm`: returns `ChatOllama` for `"ollama"`, returns `ChatOpenAI` for `"openai"`, raises on unknown provider, applies agent temperature override, wraps with retry when `max_retries > 0`
- [x] 3.5 Unit tests for `ollama_utils`: health check returns True on 200, False on connection error; list_models parses two-model response; `ModelInfo` validation

## 4. Skill loader (`knowledge-pipeline` support)

- [x] 4.1 Implement `SkillLoader` in `src/skills.py` reading `~/.claude/skills/<slug>/SKILL.md`
- [x] 4.2 `load(slugs: list[str]) -> dict[str, str]` returning slug→body; log WARNING and skip missing skills
- [x] 4.3 Allow skill root override via `AGENTFLOW_SKILLS_DIR` env or config field
- [x] 4.4 Unit tests: load existing, missing-skill warning, override path

## 5. Pydantic message contracts

- [x] 5.1 Define `AgentMessage`, `ResearchNotes`, `SynthesisDraft`, `CriticReport`, `KnowledgeBase`, `KnowledgeSection` in `src/models.py`
- [x] 5.2 Constrain `CriticReport.score` to `0.0 <= score <= 1.0`; derived `approved: bool = Field(init=False)` computed from score vs threshold
- [x] 5.3 `KnowledgeBase` requires exactly the six sections in order: Overview, Key Concepts, Examples, Best Practices, References, Summary
- [x] 5.4 Unit tests for each model: happy path + validation errors

## 6. Agents (Template Method + Registry, `knowledge-pipeline`)

- [x] 6.0 Implement `AGENT_REGISTRY` + `@register_agent(name)` decorator in `src/registry.py`
- [x] 6.0a Implement `AgentFactory.build(name, llm, config)` resolving from registry; raise `UnknownAgentError` on miss
- [x] 6.0b Discover third-party agents via Python entry points group `agentflow.agents` at startup
- [x] 6.1 Base `Agent` ABC in `src/agents/base.py`; template method `run()` = `build_prompt → build_chain → invoke_chain → validate_output`. Skill injection into `ChatPromptTemplate` system message, logging, output validation live here once. Subclasses override `build_prompt` and `validate_output`
- [x] 6.2 `Researcher` agent: `ChatPromptTemplate | BaseChatModel | StrOutputParser()` chain; output parsed into `ResearchNotes`
- [x] 6.3 `Synthesizer` agent: `ChatPromptTemplate | BaseChatModel | StrOutputParser()` chain; prior `critique_history` appended to prompt context on retry
- [x] 6.4 `Critic` agent: `ChatPromptTemplate | BaseChatModel.with_structured_output(CriticReport)` chain; no JSON regex; retry parse via LangGraph node on `ValidationError`
- [x] 6.5 `Writer` agent: `ChatPromptTemplate | BaseChatModel | StrOutputParser()` chain; result fed into Jinja2 template `src/templates/knowledge_base.md.j2` selected by `config.output.template`
- [x] 6.6 Per-agent prompt templates in `src/prompts/<agent>.j2` Jinja2 files
- [x] 6.7 Unit tests per agent using `FakeListChatModel` injected as `llm`: prompt content, output parsing, skill injection, `with_structured_output` path for Critic
- [x] 6.8 Extensibility test: define `DummyAgent` in tests, register via decorator, confirm `AgentFactory` resolves it

## 7. LangGraph pipeline + orchestrator (`swarm-runtime`)

- [x] 7.0 Define `SwarmState` TypedDict in `src/pipeline/state.py`
- [x] 7.0a Implement node functions in `src/pipeline/nodes.py`: `researcher_node`, `synthesizer_node`, `critic_node`, `writer_node`; each receives `SwarmState`, calls its agent's `run()`, returns partial state dict
- [x] 7.0b Implement `_quality_gate(state) -> str` routing function: `"synthesizer"` if `not approved and retry_count < max_retries`, else `"writer"`
- [x] 7.0c Implement `PipelineBuilder.build(config, registry) -> CompiledGraph` in `src/pipeline/builder.py`; reads `config.pipeline.stages` if set, else loads `src/pipeline/default_spec.yaml`; constructs `StateGraph[SwarmState]`
- [x] 7.0d Ship `src/pipeline/default_spec.yaml` — four-stage sequence: researcher → synthesizer → critic(conditional) → writer
- [x] 7.1 Integrate LangGraph `ainvoke` in orchestrator: `result = await graph.ainvoke({"topic": topic, "retry_count": 0, "critique_history": []})`
- [x] 7.2 Quality gate handles `on_quality_fail` modes: `regenerate_previous`, `skip`, `abort`
- [x] 7.3 Disabled stages removed from graph at build time; `PipelineBuilder` validates no enabled downstream depends on disabled node
- [x] 7.4 Implement `Orchestrator.generate(topics: list[str])` in `src/orchestrator.py`: run `ollama_health_check` (when provider=ollama), compile graph once, `asyncio.Semaphore(max_concurrent_calls)`, process topics sequentially; collaborators injected via constructor
- [x] 7.5 Write each `KnowledgeBase` to `{output.dir}/{slug(topic)}.md`; create dir if absent; error on collision unless `--force`
- [x] 7.6 Slug helper: lowercase kebab-case ASCII
- [x] 7.7 Wire `KeyboardInterrupt` / `CancelledError` → cancel tasks, close httpx client, exit 130
- [x] 7.8 Integration test (FakeListChatModel injected): full pipeline produces valid `KnowledgeBase` file with all six sections + frontmatter
- [x] 7.9 Integration test: Critic-driven regeneration triggers exactly N retries, then accepts

## 8. CLI (`cli-interface`)

- [x] 8.1 Build Typer app in `src/cli.py` with subcommands `generate`, `list-models`, `configure`
- [x] 8.2 `generate` args: `topics: list[str]`; opts: `--model`, `--output-dir`, `--config`, `--force`, `--dry-run`, `--verbose`
- [x] 8.3 `--dry-run` prints resolved config + planned output paths + topics; makes zero HTTP calls
- [x] 8.4 Rich progress per topic showing current agent + streaming token counter via `chain.astream`; full panels printed only when `--verbose`
- [x] 8.5 `list-models` calls `ollama_list_models()` and renders Rich table (name, size, modified); exits 2 on daemon failure
- [x] 8.6 `configure` interactive prompts; refuses to overwrite existing `~/.config/agentflow/config.yaml` without explicit `y` confirmation
- [x] 8.7 Exit codes: 0 success, 1 config error, 2 Ollama error, 3 file conflict, 130 SIGINT
- [x] 8.8 Loguru sink: INFO default; DEBUG with `--verbose`; format with timestamp, level, module
- [x] 8.9 Unit tests via `typer.testing.CliRunner` for each subcommand + each exit code path

## 9. Quality gates

- [x] 9.1 Achieve ≥80% pytest coverage; `pytest --cov=src --cov-fail-under=80`
- [x] 9.2 `ruff check` and `ruff format --check` pass with zero findings
- [x] 9.3 `mypy --strict src` passes
- [x] 9.4 Integration suite gated by `OLLAMA_AVAILABLE=1` env var; unit suite (FakeListChatModel) always runs
- [x] 9.5 Add GitHub Actions workflow running `make check` + `make test` on push

## 10. Documentation

- [x] 10.1 Write `README.md`: install, quickstart, config example, model swap example, provider swap example (Ollama → OpenAI), skill injection example
- [x] 10.2 Sample `agentflow.yaml` checked into repo root (both `provider: ollama` and commented `provider: openai` blocks)
- [x] 10.3 `docs/architecture.md` mirroring `design.md` decisions for end-user reference
- [x] 10.4 Document exit codes + troubleshooting (Ollama down, model not pulled) in README

## 11. Extensibility + DI container

- [x] 11.1 Implement `Container.build(config) -> Orchestrator` in `src/container.py` wiring `get_llm`, registry, pipeline spec, skill loader — single composition root
- [x] 11.2 Document plugin authoring in `docs/extending.md`: how to add an agent (decorator + entry point), how to add a provider (extend `get_llm`), how to author an output template
- [x] 11.3 Sample third-party agent package skeleton under `examples/agentflow-translator-agent/` with `pyproject.toml` declaring entry point `agentflow.agents`
- [x] 11.4 Sample alternate pipeline `examples/pipelines/runbook.yaml` adding FactChecker + Editor stages
- [x] 11.5 Sample alternate Writer template `examples/templates/runbook.md.j2` with different section structure
- [x] 11.6 Integration test: load `runbook.yaml` pipeline + custom template, run end-to-end against `FakeListChatModel`, assert output matches template
- [x] 11.7 Integration test: register a dummy agent via entry point in a test fixture, select it via config, confirm orchestrator resolves it
