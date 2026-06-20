## Why

Generating high-quality structured knowledge bases on arbitrary topics by hand is slow and inconsistent. A coordinated swarm of specialized local LLM agents (Ollama-hosted) can research, synthesize, critique, and write durable markdown artifacts without external API costs or data egress, while remaining configurable across models.

## What Changes

- Introduce a Python 3.12 multi-agent system (`agentflow`) that orchestrates Researcher, Synthesizer, Critic, and Writer agents via the `langchain-ollama` `ChatOllama` adapter, with `BaseChatModel` as the shared contract so any LangChain-compatible backend (`ChatOpenAI`, `ChatAnthropic`, etc.) can be swapped in by config.
- Default model `qwen3:27b`; any Ollama-pulled model selectable via YAML config or `--model` CLI flag.
- Add Typer-based CLI (`agentflow generate <topic>...`) producing standardized markdown knowledge-base files (Overview, Key Concepts, Examples, Best Practices, References, Summary) to a configurable output directory.
- Agent orchestration using LangGraph `StateGraph` with LCEL chains (`ChatPromptTemplate | BaseChatModel | OutputParser`); structured outputs via `llm.with_structured_output(PydanticModel)`.
- Pydantic v2 models for config, pipeline state, and agent contracts; Loguru structured logging; Ruff + MyPy enforcement.
- Skill-informed prompts: load existing `~/.claude/skills/**/SKILL.md` (e.g. `clean-code`, `python`) and inject relevant guidance into agent system prompts.
- Critic-driven quality loop: regenerate when score below threshold (configurable max retries).
- Pytest suite (unit + integration) targeting ≥80% coverage; mocked LangChain `BaseChatModel` via `FakeListChatModel` for fast tests.

## Capabilities

### New Capabilities
- `swarm-runtime`: LangGraph `StateGraph` pipeline, conditional Critic routing, skill-injected LCEL chains, and Critic-driven regeneration loop.
- `ollama-adapter`: `LLMFactory` wrapping `ChatOllama` / `ChatOpenAI` behind `BaseChatModel`; separate thin httpx utilities for health-check and model listing against Ollama `/api/tags`.
- `knowledge-pipeline`: Researcher → Synthesizer → Critic → Writer pipeline producing standardized markdown KB sections via LCEL chains and `with_structured_output`.
- `swarm-config`: YAML + env-var (`AGENTFLOW_*`) configuration with Pydantic v2 validation; per-agent overrides and skill-injection settings.
- `cli-interface`: Typer + rich CLI exposing `generate`, `list-models`, `configure`, `dry-run`.

### Modified Capabilities
<!-- none; greenfield project -->

## Impact

- New package `agentflow/` (src layout) with `pyproject.toml`, Ruff/MyPy config, pytest config.
- New dependencies: `langchain-ollama>=0.3`, `langchain-core>=0.3`, `langgraph>=0.4`, `langchain-openai>=0.3`, `httpx>=0.28` (health-check + model listing only), `pydantic>=2.10`, `pydantic-settings`, `pyyaml>=6.0`, `typer>=0.15`, `rich`, `loguru>=0.7`, `jinja2`; dev: `pytest>=8.4`, `pytest-asyncio`, `pytest-cov`, `ruff>=0.9`, `mypy>=1.13`.
- Runtime dependency on a reachable Ollama daemon (default `http://localhost:11434`) with the configured model pulled.
- Reads (read-only) skill markdown from `~/.claude/skills/` when present; degrades gracefully if absent.
- Writes generated KB files to configurable `output_dir` (default `./kb/`); no other filesystem or network side effects.
- No breaking changes — greenfield capability.
