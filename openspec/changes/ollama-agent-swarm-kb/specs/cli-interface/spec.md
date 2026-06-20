## ADDED Requirements

### Requirement: Typer-based CLI entry point
The system SHALL expose a Typer application registered as the console script `agentflow` in `pyproject.toml`. The app MUST provide the subcommands `generate`, `list-models`, and `configure`.

#### Scenario: `agentflow --help` lists subcommands
- **WHEN** the user runs `agentflow --help`
- **THEN** the output includes `generate`, `list-models`, and `configure` with one-line descriptions

### Requirement: `generate` subcommand
The `generate` subcommand SHALL accept one or more positional topic arguments and the options `--model <name>`, `--output-dir <path>`, `--config <path>`, `--force`, `--dry-run`, `--verbose`. It MUST run the full pipeline per topic sequentially and exit 0 on success, non-zero on any failure.

#### Scenario: Multiple topics generate multiple files
- **WHEN** `agentflow generate "Topic A" "Topic B"` succeeds
- **THEN** two markdown files exist in the output directory and the exit code is 0

#### Scenario: --model overrides config
- **WHEN** the loaded config has `model.name=qwen3:27b` and the user runs `agentflow generate "X" --model llama3.2:3b`
- **THEN** the pipeline calls Ollama with `model="llama3.2:3b"`

#### Scenario: --dry-run prints plan without calling Ollama
- **WHEN** `agentflow generate "X" --dry-run` runs
- **THEN** the CLI prints the resolved config, the topics, and the output paths, and exits 0 without any HTTP request to Ollama

### Requirement: `list-models` subcommand
The `list-models` subcommand SHALL call `OllamaAdapter.list_models()` and print a Rich table with columns `name`, `size`, `modified`. It MUST exit non-zero if the daemon is unreachable.

#### Scenario: Healthy daemon prints table
- **WHEN** the daemon has two models pulled and `agentflow list-models` runs
- **THEN** a Rich table with two data rows is printed and the exit code is 0

### Requirement: `configure` subcommand
The `configure` subcommand SHALL launch an interactive prompt (using Rich/Typer prompts) writing a new `~/.config/agentflow/config.yaml`. If the file already exists it MUST require explicit confirmation before overwriting.

#### Scenario: Existing config requires confirmation
- **WHEN** `~/.config/agentflow/config.yaml` exists and the user runs `agentflow configure`
- **THEN** the CLI prompts `"Overwrite existing config? [y/N]"` and aborts with no file changes on `N`

### Requirement: Rich progress display
During `generate`, the CLI SHALL render per-topic Rich progress indicators showing the current agent (Researcher / Synthesizer / Critic / Writer) and streamed token count. When `--verbose` is set, full streamed text for each agent MUST be printed inside a Rich panel.

#### Scenario: Non-verbose run shows progress only
- **WHEN** `agentflow generate "X"` runs without `--verbose`
- **THEN** stdout shows progress indicators per agent stage but NOT the full agent response bodies

### Requirement: Unix-style exit codes
The CLI SHALL exit with `0` on success, `1` on configuration / validation errors, `2` on Ollama daemon errors, `3` on file conflicts without `--force`, and `130` on user interrupt (SIGINT).

#### Scenario: File conflict exit code
- **WHEN** an output file already exists and `--force` is not set
- **THEN** the CLI exits with code 3
