# Agentflow

**Async-first, locally run knowledge-base generator powered by a LangGraph multi-agent pipeline.**

Give it a topic or URL → it researches, writes, and critiques a structured, RAG-ready knowledge base.

---

## Pipeline

![Agentflow Pipeline](docs/pipeline.svg)

```
START → researcher? → writer → critic? → END
                        ↑         |
                        └─────────┘ (score < threshold → revise)
```

| Agent | Role | Configurable |
|---|---|---|
| **Researcher** | Plans queries, runs web search, structures research notes | optional |
| **Writer** | Transforms notes into a structured `KnowledgeBase` JSON | mandatory |
| **Critic** | Scores output; routes back to Writer if quality threshold not met | optional |

---

## Output Layout

Each run writes to `./kb/{slug}/`:

```
kb/
└── {topic-slug}/
    ├── main.md                          # full knowledge base
    └── references/
        └── {feature-slug}/
            ├── index.md                 # overview + internals + use cases
            ├── examples.md              # annotated code examples
            ├── api.md                   # API reference + configuration
            └── best-practices.md        # best-practice and gotcha tags
```

Slugs are chosen by the Writer agent from the document title — short, meaningful, kebab-case.

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.12+ |
| [Ollama](https://ollama.com) | latest |
| Node.js | 20+ (UI only) |
| PostgreSQL | 15+ (optional, production memory) |

Pull a model before running:

```bash
ollama pull qwen3.5:9b
```

---

## Quick Start

```bash
# 1. Clone and install
git clone <repo-url> agentflow
cd agentflow
pip install -e ".[dev,ui]"

# 2. Generate a knowledge base (CLI)
agentflow generate "Python asyncio patterns"

# 3. Or pass a URL
agentflow generate "https://magazine.sebastianraschka.com/p/technical-deepseek-analysis-this"
```

Output lands in `./kb/{slug}/main.md`.

---

## Development Setup

```bash
# Create isolated virtualenv
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,ui]"
```

### Run the Server + UI

```bash
# Terminal 1 — backend server (port 4000)
make server

# Terminal 2 — UI dev server (port 8080)
cd ui && npm install && npm run dev
```

Open [http://localhost:8080](http://localhost:8080) to use the AgentSwarm visual dashboard.

### CLI Targets

```bash
# Run pipeline via server (events appear in UI)
make cli TOPIC='"Redis caching patterns"'

# Run pipeline directly in virtualenv (no server needed)
make cli-local TOPIC='"Redis caching patterns"'

# Dry-run: show resolved config, no LLM calls
make cli-dry TOPIC='"Redis caching patterns"'
```

---

## Configuration

Config search order: `--config flag` → `./agentflow.yaml` → `~/.config/agentflow/config.yaml`

```yaml
provider: ollama          # ollama | openai

model:
  name: qwen3.5:9b
  temperature: 0.25
  num_predict: 4096
  num_ctx: 64000

critic:
  threshold: 0.70         # >= threshold → approved
  max_retries: 1
  on_quality_fail: regenerate_previous  # regenerate_previous | skip | abort

output:
  dir: ./kb
  force: false            # true → overwrite existing output

memory:
  enabled: true
  backend: memory         # memory (dev) | postgres (production)
  embedding_model: embeddinggemma:latest
```

**Environment overrides** use `AGENTFLOW_` prefix with `__` for nesting:

```bash
AGENTFLOW_MODEL__NAME=llama3.2:3b
AGENTFLOW_OLLAMA__BASE_URL=http://localhost:11434
AGENTFLOW_AGENTS__CRITIC__REASONING=false
AGENTFLOW_MEMORY__BACKEND=postgres
```

### Switch to OpenAI

```yaml
provider: openai
openai:
  api_key: sk-...
  base_url: https://api.openai.com/v1
model:
  name: gpt-4o
```

---

## Code Quality

```bash
# Format
ruff format src tests

# Lint
ruff check src tests

# Type check
mypy --strict src

# Run all checks
make check
```

---

## Testing

```bash
# All tests with coverage
make test

# Specific test
pytest tests/unit/test_orchestrator.py -v

# Coverage report
pytest tests/ --cov=src --cov-report=html
open htmlcov/index.html
```

Coverage minimum: **80%**. Critical modules (models, pipeline, agents) target **100%**.

---

## Project Structure

```
src/
├── cli.py              # Typer CLI: generate / configure / list-models / skills
├── config.py           # SwarmConfig, YAML + env loading
├── container.py        # DI root: plugins, skills, checkpointer, orchestrator
├── orchestrator.py     # Graph execution and KB file output
├── llm.py              # get_llm() — only LLM factory
├── models.py           # ResearchNotes, CriticReport, KnowledgeBase contracts
├── slug.py             # KB folder naming (URL-aware slugify)
├── agents/
│   ├── base.py         # Agent lifecycle, streaming, tool loop, events
│   ├── researcher.py   # Research notes with web search tools
│   ├── writer.py       # KnowledgeBase JSON parsing + markdown fallback
│   └── critic.py       # Quality scoring with JSON/regex fallback
├── pipeline/
│   ├── state.py        # SwarmState TypedDict
│   ├── builder.py      # StateGraph construction, skill/tool resolution
│   └── nodes.py        # Node wrappers, timeout/retry, critic routing
├── prompts/            # Jinja2 agent prompt templates
├── tools/              # Web search, codebase analysis, validation, MCP
├── memory/             # LangGraph store (InMemory / Postgres)
├── database/           # SQLAlchemy run state, queue, sessions
└── server/             # Starlette API, Socket.IO, queue workers
ui/                     # React 19 + Vite + Tailwind v4 dashboard
docs/                   # Architecture docs, pipeline.svg, knowledge base
tests/                  # Unit + integration tests
```

---

## Key Invariants

- `src/llm.py::get_llm()` is the **only** LLM factory — never instantiate models elsewhere.
- Agents receive `BaseChatModel`, never raw HTTP clients.
- Agent subclasses implement `build_chain()`, `get_chain_inputs()`, `process_output()` — do not override `Agent.run()`.
- Critic uses `StrOutputParser` + JSON/regex fallback, not `with_structured_output()`.
- Set `agents.critic.reasoning: false` for Ollama models that use `<think>` blocks.
- Tool names resolve from `src/tools/registry.py` — unknown tools fail clearly at startup.
- UI API calls use relative `/api/...` paths — never hardcode `localhost:4000`.

---

## Run Logs

Every run writes prompt + response logs to:

```
./logs/{YYYY-MM-DD_HHMM}_{topic-slug}_{model-slug}_{run_id}/
├── researcher_prompt.txt
├── researcher_response.txt
├── writer_prompt.txt
├── writer_response.txt
└── critic_prompt.txt / critic_response.txt
```

Retry attempts are indexed: `writer_prompt_2.txt`, `writer_response_2.txt`, etc.

---

## Docker

```bash
docker compose up --build
```

The compose file starts the backend server and (optionally) a Postgres instance for production memory.

---

## MCP Servers

Register external tool servers in `agentflow.yaml`:

```yaml
mcp_servers:
  filesystem:
    transport: stdio
    command: npx
    args: [-y, "@modelcontextprotocol/server-filesystem", "/tmp"]
  weather:
    transport: http
    url: http://localhost:8080/mcp
```

Tools auto-register at startup and are available to any agent configured with them.

---

## Remotion Explainer Video

```bash
cd agentflow-presentation
npm install
npm run dev                                              # preview
npx remotion still Agentflow --frame=300 --scale=0.25   # still frame
```

---

## Guides

- [`AGENTS.md`](AGENTS.md) — authoritative guide for AI agents working in this repo
- [`docs/project-knowledge-base.md`](docs/project-knowledge-base.md) — canonical feature inventory
- [`agentflow.yaml`](agentflow.yaml) — default runtime configuration
