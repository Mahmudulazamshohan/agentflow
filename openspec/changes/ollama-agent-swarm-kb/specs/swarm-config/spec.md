## ADDED Requirements

### Requirement: Pydantic v2 configuration model
The system SHALL define a `SwarmConfig` Pydantic v2 `BaseModel` covering `provider` (`"ollama"` | `"openai"`), `ollama` (base_url, request_timeout, max_retries), `openai` (api_key, base_url), `model` (name, temperature, num_predict, num_ctx, max_retries), `runtime` (max_concurrent_calls), `critic` (threshold, max_retries, parse_retries), `output` (dir, force), and `agents` (per-agent overrides + skill list). The default `model.name` MUST be `"qwen3:27b"` and `provider` MUST default to `"ollama"`.

#### Scenario: Defaults validate
- **WHEN** `SwarmConfig()` is instantiated with no arguments
- **THEN** validation succeeds and `config.model.name == "qwen3:27b"`, `config.provider == "ollama"`, `config.ollama.base_url == "http://localhost:11434"`

#### Scenario: Invalid value rejected
- **WHEN** a config sets `critic.threshold = 1.5`
- **THEN** Pydantic raises `ValidationError` at load time

### Requirement: YAML config file discovery
The system SHALL search for a configuration file in this order: (1) path passed via `--config` flag, (2) `./agentflow.yaml`, (3) `~/.config/agentflow/config.yaml`. The first match wins. If none found, built-in defaults MUST be used.

#### Scenario: CLI flag wins over working-directory config
- **WHEN** both `./agentflow.yaml` and `--config /tmp/other.yaml` are present
- **THEN** values from `/tmp/other.yaml` are loaded

#### Scenario: No config files present uses defaults
- **WHEN** no config file exists at any search location and `--config` is not given
- **THEN** `SwarmConfig()` defaults are used without error

### Requirement: Environment variable overrides
The system SHALL allow environment variables prefixed `AGENTFLOW_` with double-underscore nesting to override any config value (e.g. `AGENTFLOW_MODEL__NAME=llama3.2:3b` overrides `model.name`, `AGENTFLOW_PROVIDER=openai` overrides provider). Env vars MUST take precedence over file values.

#### Scenario: Env var overrides file value
- **WHEN** YAML sets `model.name: qwen3:27b` and the env has `AGENTFLOW_MODEL__NAME=llama3.2:3b`
- **THEN** the loaded `config.model.name == "llama3.2:3b"`

### Requirement: Provider-based LLM selection
The `SwarmConfig.provider` field SHALL drive `LLMFactory.from_config(config) -> BaseChatModel` to return the correct LangChain chat model. Valid providers are `"ollama"` and `"openai"`. Unknown providers MUST be rejected at validation time.

#### Scenario: Provider "ollama" selects ChatOllama
- **WHEN** config sets `provider: "ollama"`
- **THEN** `LLMFactory.from_config(config)` returns a `ChatOllama` instance with the configured base_url and model name

#### Scenario: Provider "openai" selects ChatOpenAI
- **WHEN** config sets `provider: "openai"` and `openai.api_key` is set
- **THEN** `LLMFactory.from_config(config)` returns a `ChatOpenAI` instance

#### Scenario: Unknown provider rejected at load
- **WHEN** config sets `provider: "nonexistent"`
- **THEN** `SwarmConfig` validation raises naming the unknown provider and listing the supported providers

### Requirement: Configurable pipeline topology
The `SwarmConfig.pipeline` field SHALL define an ordered list of `PipelineStage(name, agent, inputs, on_quality_fail, retries, enabled)` entries. The orchestrator MUST execute stages per the spec rather than a hardcoded sequence. Stage `inputs` MUST reference earlier stage names or the initial `topic` input.

#### Scenario: Add a new stage by config alone
- **WHEN** the operator inserts a stage `{name: "factcheck", agent: "fact_checker", inputs: ["research"]}` between research and synthesis
- **THEN** the pipeline runs Researcher → FactChecker → Synthesizer → Critic → Writer with no code changes

#### Scenario: Cycle in stage inputs rejected
- **WHEN** config defines stage A with inputs `["B"]` and stage B with inputs `["A"]`
- **THEN** `SwarmConfig` validation raises `"Cycle detected in pipeline stages: A → B → A"`

#### Scenario: Stage references unknown agent
- **WHEN** a stage names `agent: "translator"` and no agent is registered under that name
- **THEN** validation raises naming the missing agent and listing registered agents

### Requirement: Per-agent overrides
The config SHALL allow per-agent overrides for `temperature`, `num_predict`, `system_prompt_append`, `skills`, and `enabled`. Setting `enabled: false` for any agent MUST cause the orchestrator to skip that stage (Critic disabled = no quality loop; Writer disabled is rejected at load time).

#### Scenario: Disabled Critic skips quality loop
- **WHEN** `agents.critic.enabled = false`
- **THEN** the pipeline produces output from Researcher → Synthesizer → Writer with no Critic call and no regeneration

#### Scenario: Disabled Writer rejected
- **WHEN** `agents.writer.enabled = false` is loaded
- **THEN** `SwarmConfig` validation raises explaining Writer is required

### Requirement: Per-agent LLM instances from shared config
Each agent SHALL receive its own `BaseChatModel` instance built by `LLMFactory.from_config(config, agent_overrides=config.agents.<name>)`, allowing per-agent `temperature` and `num_predict` overrides while sharing the global `provider`, `model.name`, and `ollama.base_url`.

#### Scenario: Critic uses lower temperature than Researcher
- **WHEN** config sets `model.temperature=0.7` globally and `agents.critic.temperature=0.1`
- **THEN** the `BaseChatModel` injected into `Critic` has `temperature=0.1` while `Researcher`'s has `temperature=0.7`
