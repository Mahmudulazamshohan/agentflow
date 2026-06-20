## ADDED Requirements

### Requirement: Four-agent pipeline
The system SHALL implement the agents Researcher, Synthesizer, Critic, and Writer, each as a separate module with a defined `async def run(...)` entry point and an injected `BaseChatModel` dependency (from `langchain-core`).

#### Scenario: Each agent independently invokable
- **WHEN** a test instantiates `Researcher(llm=FakeListChatModel(responses=["notes"]), config=cfg).run(topic="X")`
- **THEN** the call returns a `ResearchNotes` Pydantic model without requiring any other agent

### Requirement: LCEL chains with LangChain primitives
Each agent SHALL compose its inference as an LCEL chain using `ChatPromptTemplate` from `langchain-core.prompts` piped to the injected `BaseChatModel`. Agents that return structured data (Critic, Writer metadata) SHALL use `llm.with_structured_output(PydanticModel)` rather than manual JSON parsing.

#### Scenario: Researcher chain returns string
- **WHEN** `Researcher.run(topic="Python asyncio")` executes
- **THEN** the chain is `prompt | llm | StrOutputParser()` and returns a `str` parsed into `ResearchNotes`

#### Scenario: Critic chain returns CriticReport directly
- **WHEN** `Critic.run(draft=synthesis_draft)` executes
- **THEN** the chain is `prompt | llm.with_structured_output(CriticReport)` and `CriticReport.score` is always `0.0 <= score <= 1.0` without additional parsing code

### Requirement: Standardized markdown output structure
The Writer agent SHALL emit a markdown document containing exactly these top-level H2 sections in this order: `## Overview`, `## Key Concepts`, `## Examples`, `## Best Practices`, `## References`, `## Summary`. The document MUST begin with YAML frontmatter containing keys `title`, `topic`, `generated_at` (ISO 8601), `model`, and `swarm_version`.

#### Scenario: Output contains all required sections in order
- **WHEN** the pipeline completes for topic "Python asyncio"
- **THEN** the generated markdown's H2 headers extracted in document order equal `["Overview", "Key Concepts", "Examples", "Best Practices", "References", "Summary"]`

#### Scenario: Frontmatter present and parseable
- **WHEN** the generated file is parsed as YAML frontmatter + markdown body
- **THEN** the frontmatter dict contains all five required keys with non-empty values

### Requirement: Skill-informed agent prompts
Each agent's `ChatPromptTemplate` system message SHALL include the concatenated body of any skills listed under `swarm.agents.<agent_name>.skills` in the configuration, loaded via the `SkillLoader` from `~/.claude/skills/<slug>/SKILL.md`. Missing skills MUST log a WARNING and be skipped without failing the pipeline.

#### Scenario: Configured skill content is injected
- **WHEN** `Writer` config sets `skills: ["clean-code", "python"]` and both files exist
- **THEN** the Writer's effective `ChatPromptTemplate` system message contains the text from both skill files under a `## Project Guidance` header

#### Scenario: Missing skill degrades gracefully
- **WHEN** a configured skill slug has no corresponding `SKILL.md` on disk
- **THEN** a WARNING is logged naming the missing skill and the pipeline continues using only the available skills

### Requirement: Critic produces structured reports
The Critic agent SHALL return a `CriticReport` Pydantic model with fields `score: float` (constrained `0.0 <= score <= 1.0`), `issues: list[str]`, `approved: bool` (true iff `score >= swarm.critic.threshold`), and `rationale: str`. Structured binding via `llm.with_structured_output(CriticReport)` is the sole parsing path; no JSON regex fallback.

#### Scenario: Score is bounded
- **WHEN** the underlying model returns a score outside [0,1]
- **THEN** Pydantic validation raises and the LangGraph graph retries the critic node up to `swarm.critic.parse_retries` times before failing the topic

### Requirement: Agent base class with template method
The system SHALL provide an `Agent` ABC exposing template method `async def run(context: AgentContext) -> AgentOutput` that orchestrates `build_prompt → build_chain → invoke_chain → validate_output`. Subclasses MUST override only `build_prompt` and `validate_output`; chain construction (`prompt | llm` or `prompt | llm.with_structured_output(...)`), skill injection, logging, and output validation MUST live in the base class.

#### Scenario: New agent in minimal code
- **WHEN** a developer writes a new agent subclassing `Agent`, overriding only `build_prompt` and `validate_output`, and registering via `@register_agent("editor")`
- **THEN** the agent inherits skill injection, logging, chain wiring, and `BaseChatModel` invocation without re-implementing them

### Requirement: Writer output is template-driven
The Writer agent SHALL render its markdown output via a Jinja2 template selected by `config.output.template` (default `templates/knowledge_base.md.j2`). Templates MUST declare required context keys in a header comment; the loader MUST raise at startup if a configured template references undeclared keys or omits required keys.

#### Scenario: Operator swaps to runbook template
- **WHEN** `config.output.template = "templates/runbook.md.j2"` is set and that template exists
- **THEN** the Writer renders generated KB files using the runbook template's sections instead of the default six-section knowledge_base template

#### Scenario: Template missing required context key
- **WHEN** the active template references `{{ generated_at }}` but the template header omits it from declared keys
- **THEN** the loader raises a `TemplateContractError` at startup naming the missing key

### Requirement: KB files written to output directory
The pipeline SHALL write one markdown file per topic to `swarm.output.dir` (default `./kb/`). Filenames MUST be `{slug(topic)}.md` where `slug` is lowercase kebab-case ASCII. Existing files MUST NOT be silently overwritten unless `--force` is set; otherwise the CLI MUST exit with an error naming the conflicting file.

#### Scenario: File collision without --force errors
- **WHEN** `./kb/python-asyncio.md` already exists and `generate "Python asyncio"` runs without `--force`
- **THEN** no file is written and the CLI exits non-zero with message `"Output exists: ./kb/python-asyncio.md (use --force to overwrite)"`

#### Scenario: Output directory is created if missing
- **WHEN** `swarm.output.dir` does not exist at run time
- **THEN** the directory is created with `parents=True, exist_ok=True` before the first write
