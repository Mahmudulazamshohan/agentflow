# Project Knowledge Base

This is the canonical feature inventory and source of truth for Agentflow.

---

## 1. System Features & Architecture

### Core Pipeline
Agentflow builds a research-driven knowledge-base generation pipeline using LangGraph:
- **Graph shape**: `START -> researcher? -> writer -> critic? -> END` (where critic can loop back to writer).
- **Researcher (optional)**: Plans search queries, executes them using `web_search`, and structures raw research notes.
- **Writer (mandatory)**: Transforms research notes into a detailed `KnowledgeBase` JSON object.
- **Critic (optional)**: Scores completed knowledge bases on depth and compliance. Triggers revision if score is under threshold.

### Resilient Queue Worker
- The API/Socket.IO backend (`src/server/server.py`) hosts a background queue worker.
- When a run is cancelled, only the specific pipeline task is aborted; the worker task itself swallows `asyncio.CancelledError` and safely processes the next item in the queue instead of freezing.

---

## 2. AI-Optimized Output Format

To ensure generated Markdown files under `./kb/` are optimal for retrieval by downstream AI models and RAG database systems, the output implements the following structured elements:

### Contextualized Headers
- Instead of flat headers (e.g. `## Examples`), headings are dynamically serialized as `## {section_title}: {kb_title}` (e.g. `## Examples: shadcn/ui Code Implementations`).
- This preserves document context inside vector chunks after RAG splitting.

### JSON-LD Metadata Block
- An embedded `<metadata>` block containing structured JSON is written directly below the YAML frontmatter.
- JSON structure:
  ```json
  {
    "@context": "https://schema.org",
    "@type": "TechArticle",
    "headline": "<KB Title>",
    "subject": "<Topic/URL>",
    "category": "<Category>",
    "keyConcepts": ["<Concept 1>", "<Concept 2>"],
    "dependencies": ["<Dependency 1>"],
    "coreUtils": ["<Utility 1>"]
  }
  ```

### Semantic XML Sub-blocks
- **Glossary**: Crucial terminology inside the `Key Concepts` section is wrapped within `<glossary>` tags.
- **Best Practices & Gotchas**: Guidelines and recommendations are wrapped in `<best-practice id="...">` tags, and pitfalls/gotchas are wrapped in `<gotcha id="...">` tags.
- **Annotated Code**: Every code block inside the `Examples` section starts with path and purpose comments (`// Path: ...` / `// Purpose: ...`).

---

## 3. Configuration & CLI

- **Config File**: `agentflow.yaml` (loaded via Pydantic v2 + env overrides using `AGENTFLOW_` prefix).
- **Local Ollama Defaults**: The checked-in config is tuned for an Apple M4 Pro with 48 GB unified memory using the installed `qwen3.5:9b`, `num_ctx: 64000`, `ollama.keep_alive: 30m`, disabled researcher/writer reasoning, reduced tool-loop limits, and one critic retry. Once `qwen3.5:9b-mlx` is fully pulled, switch `model.name` to that MLX variant for the best Apple Silicon Qwen3.5 profile.
- **Output Settings**:
  - `output.dir`: Target directory for generated KB files (defaults to `./kb`).
  - `output.force`: If true, overwrites existing files.
  - `output.template`: Jinja2 template for KB rendering (defaults to `knowledge_base.md.j2`).

### Knowledge Base Output Layout

The orchestrator writes each topic to a folder under `output.dir`:
- Full artifact: `kb/{topic-slug}/main.md`
- Feature references: `kb/{topic-slug}/references/{feature-slug}/index.md`
- Feature examples: `kb/{topic-slug}/references/{feature-slug}/examples.md`
- Feature API reference: `kb/{topic-slug}/references/{feature-slug}/api.md`
- Feature best practices: `kb/{topic-slug}/references/{feature-slug}/best-practices.md`

`output.force: false` prevents overwriting an existing `main.md`; set `output.force: true` or pass `--force` to overwrite.

Writer fallback preserves feature references from researcher output when the model returns invalid JSON. Researcher section parsing recognizes `###` through `######` headings, so nested headings such as `#### Feature: Job Lifecycle` still populate `ResearchNotes.sections["feature:..."]` and allow `references/{feature-slug}/` files to be written. If the researcher's final text is empty but per-feature research was saved to memory, the writer fallback can recover `feature:*` entries from the `research` memory namespace so reference folders are still generated.

Writer validation tools include `verify_knowledge_base_json`, `check_section_depth`, `check_feature_depth`, `format_markdown_reference`, and `recall_memory`. `check_feature_depth` accepts either a JSON string or a JSON object for `feature_json`, matching the model behavior seen in tool-calling runs and preventing repeated schema-validation retries that can exhaust the writer timeout.

---

## 4. Run Execution Logging

Every prompt sent to the LLM and the raw response returned by the agents is logged:
- **Location**: `./logs/{YYYY-MM-DD_HHMM}_{topic-slug}_{model-slug}_{run_id}/` in the current working directory, making recent runs easy to identify by date, topic, model, and run id.
- **Compatibility Alias**: When supported by the filesystem, `./logs/{run_id}` is created as a symlink to the human-readable run folder for older lookup habits and scripts.
- **Files**:
  - Rendered prompt: `{agent_name}_prompt.txt`
  - Raw response: `{agent_name}_response.txt`
- **Retry Handling**: Consecutive attempts or loops (e.g. Writer/Critic revisions) are recorded in indexed files (e.g., `{agent_name}_prompt_{attempt}.txt` and `{agent_name}_response_{attempt}.txt`).

---

## 5. Built-in Agent Tools

Agentflow includes a suite of generic codebase analysis tools to allow agents to discover, explore, and search the repository structure:
- **`list_dir_tree`**: Recursively outputs a directory structure tree with configurable depth (excluding common directories like `node_modules`, `.git`, `.venv`, etc.).
- **`glob_files`**: Finds all workspace files matching a glob pattern (e.g. `src/**/*.py`).
- **`grep_code`**: Searches for specific substrings or regex patterns within filtered codebase files, returning matched lines with line numbers.
- **`view_file_content`**: Reads range-bounded text contents of files with line numbers.

### Tool Execution Safeguards (`src/agents/base.py::_execute_tool`)
- **Result caching**: Idempotent built-in tools (web/codebase/writer-validator tools listed in `CACHEABLE_TOOLS` in `src/tools/cache.py`) are served from a TTL cache (default 300s, max 128 entries). Identical tool calls — same name + args — within the window return the cached result instead of re-executing, cutting latency and token cost across retry loops. Memory tools, `load_skill`, and dynamic MCP tools are never cached. Error results (string starting with `error`) are not cached.
- **Result size cap**: Every tool result is truncated to `_MAX_TOOL_RESULT_CHARS` (16000) before being fed back to the model, protecting smaller local models' context windows from oversized `fetch_url_batch`/`fetch_url` output.

### Web Tool Notes (`src/tools/web_search.py`)
- `web_search` returns up to 15 DuckDuckGo results (title, URL, 1200-char snippet) and retries up to 3× with backoff against DDG rate-limiting.
- `fetch_url`, `fetch_url_batch`, and `fetch_url_page` share a single `_TextExtractor` / `_get_page_text` helper; page fetch reuses the same readable-text extraction path.

---

## 6. UI Flow Graph

The run detail page uses React Flow custom nodes and edges to visualize stage-to-stage execution.
- Node connector handles stay visible across idle, active, completed, cancelled, and errored states through explicit contrast rings and elevated z-index styling.
- Sequential pipeline edges keep medium baseline opacity before activation so connections remain readable against the canvas background.
- Changing to a different run resets persisted node drag positions with an effect keyed to `run_id`, avoiding render-time state updates inside the graph component.
- The agent detail panel parses streamed `agent:thinking` messages into Response, Tools, and Thinking views. Tool call events (`[Tool Call] ...` / `[Tool Result] ...`) render inline in the Response view as expandable tool cards while the Tools tab keeps the full args/result inspection view.

---

## 7. Remotion Explainer Video

The `agentflow-presentation/` package is a Remotion 4 project that renders a 1280x720 explainer composition named `Agentflow`.
- **Composition**: `src/Composition.tsx` exports `AgentflowVideo`, `agentSwarmVideoDuration`, and `agentSwarmVideoFps`.
- **Timing**: The video runs for 2585 frames at 30 fps (86.16 seconds total), dynamically split to match each voiceover's length: Scene 1 (761 frames), Scene 2 (399 frames), Scene 3 (459 frames), Scene 4 (543 frames), and Scene 5 (423 frames).
- **Visual direction**: The current composition uses a Kenya Hara off-white/sand minimalist editorial theme with soft grids, clean structural panels, and warm vermilion/green color accents.
- **Narrative**: The scenes explain: Ingestion/queue worker with asyncio protection, LangGraph multi-agent execution loop, Critic quality gate score iterations, semantic Markdown output formatting (XML, metadata, splits), and the visual dashboard.
- **Audio Integration**: Each of the 5 scenes is accompanied by a scene-wise spoken voiceover file (`scene1.wav` through `scene5.wav` in the public directory) generated using the `audio-generator` skill (Qwen3-TTS), dynamically layered under a low-volume ambient background track.
- **Rendering rules**: Animations use Remotion frame-based APIs (`useCurrentFrame`, `interpolate`, `Easing`, and `Sequence`); CSS transitions/animations are intentionally avoided for deterministic renders.
- **Commands**: Run `npm run dev` inside `agentflow-presentation/` for Remotion Studio, `npm run lint` for TypeScript/ESLint checks, and Remotion CLI commands such as `npx remotion still Agentflow --frame=120 --scale=0.25` for frame checks.

---

## 8. Agent Instruction Documents

`AGENTS.md` and `CLAUDE.md` provide workspace instructions for AI coding agents.
- **`AGENTS.md`**: Full authoritative guide for all agents, including first-step context gathering, mandatory skill use, architecture invariants, config, testing, development commands, and known pitfalls.
- **`CLAUDE.md`**: Claude Code quick-start companion aligned with `AGENTS.md`, optimized for fast local development context.
- **Alignment rule**: Changes to agent-facing instructions must keep `AGENTS.md`, `CLAUDE.md`, and this project knowledge base consistent.
- **Mandatory skill use**: Coding assistants must read relevant installed skills before editing, while Agentflow runtime agents use `SkillLoader` and `agents.<name>.skills` for prompt-time skill injection.
