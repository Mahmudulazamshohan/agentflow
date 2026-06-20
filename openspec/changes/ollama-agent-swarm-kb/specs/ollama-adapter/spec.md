## ADDED Requirements

### Requirement: LangChain BaseChatModel as the LLM contract
All agents and pipeline nodes SHALL receive a `langchain_core.language_models.chat_models.BaseChatModel` instance, NOT any vendor-specific class. The concrete implementation for Ollama is `ChatOllama` from `langchain-ollama`; swapping to `ChatOpenAI` or any other provider MUST require only a config change.

#### Scenario: Provider swap requires no agent code change
- **WHEN** `SwarmConfig.provider` is changed from `"ollama"` to `"openai"`
- **THEN** `LLMFactory.from_config(config)` returns a `ChatOpenAI` instance and all agents invoke it via `BaseChatModel.ainvoke` with zero agent-code changes

#### Scenario: Default provider returns ChatOllama
- **WHEN** `SwarmConfig()` is instantiated with no arguments
- **THEN** `LLMFactory.from_config(config)` returns a `ChatOllama` configured with `base_url="http://localhost:11434"` and `model="qwen3:27b"`

### Requirement: LCEL chain construction per agent
Each agent SHALL build its inference chain as `chain = prompt | llm` where `prompt` is a `ChatPromptTemplate` from `langchain-core`. For structured outputs (Critic, Writer), the chain SHALL use `llm.with_structured_output(PydanticModel)` to bind the schema, returning the parsed Pydantic instance directly.

#### Scenario: Researcher uses StrOutputParser
- **WHEN** `Researcher.run(topic="X")` is called
- **THEN** the LCEL chain is `ChatPromptTemplate | BaseChatModel | StrOutputParser` and returns a raw string for downstream synthesis

#### Scenario: Critic uses with_structured_output
- **WHEN** `Critic.run(draft=...)` is called
- **THEN** the LCEL chain is `ChatPromptTemplate | BaseChatModel.with_structured_output(CriticReport)` and returns a validated `CriticReport` Pydantic instance without manual JSON parsing

#### Scenario: Streaming via astream
- **WHEN** an agent's chain is invoked with `async for chunk in chain.astream(inputs):`
- **THEN** token chunks are yielded incrementally as `AIMessageChunk` or string fragments per the chain's output type

### Requirement: Health check before run
The system SHALL expose `async def ollama_health_check(base_url: str, timeout: float = 5.0) -> bool` in `src/ollama_utils.py` using a lightweight `httpx.AsyncClient` `GET {base_url}/api/tags`. The orchestrator MUST call this before starting any pipeline when provider is `"ollama"` and abort with an actionable error if it returns `False`.

#### Scenario: Daemon down at startup
- **WHEN** Ollama daemon is not running and the orchestrator starts with provider `"ollama"`
- **THEN** the CLI exits non-zero printing `"Ollama daemon unreachable at <base_url>. Start it with: ollama serve"`

#### Scenario: Non-Ollama provider skips health check
- **WHEN** `SwarmConfig.provider = "openai"`
- **THEN** `ollama_health_check` is NOT called and the orchestrator proceeds directly to graph compilation

### Requirement: Model listing
The system SHALL expose `async def ollama_list_models(base_url: str) -> list[ModelInfo]` in `src/ollama_utils.py` parsing `GET {base_url}/api/tags`. `ModelInfo` is a Pydantic model with `name: str`, `size_bytes: int`, `modified_at: datetime` fields. This utility is used exclusively by the `list-models` CLI subcommand.

#### Scenario: list_models returns parsed entries
- **WHEN** `ollama_list_models(base_url)` is awaited against a daemon with two models pulled
- **THEN** the returned list has length 2 and each entry validates as `ModelInfo`

### Requirement: LLMFactory configuration wiring
`LLMFactory.from_config(config: SwarmConfig) -> BaseChatModel` in `src/llm.py` SHALL read `config.provider` and return:
- `"ollama"` → `ChatOllama(model=config.model.name, base_url=config.ollama.base_url, temperature=config.model.temperature, num_predict=config.model.num_predict)`
- `"openai"` → `ChatOpenAI(model=config.model.name, api_key=config.openai.api_key, base_url=config.openai.base_url, temperature=config.model.temperature)`
- Unknown provider → raise `ValueError` with list of supported providers

#### Scenario: Temperature is forwarded
- **WHEN** config sets `model.temperature = 0.1`
- **THEN** the returned `ChatOllama` instance is constructed with `temperature=0.1`

### Requirement: In-process test double via FakeListChatModel
Tests SHALL use `langchain_core.language_models.fake_chat_models.FakeListChatModel` (or `FakeStreamingListLLM`) as the test double injected in place of `ChatOllama`. No `httpx` mocking or `respx` fixtures are required for agent unit tests.

#### Scenario: Agent test uses FakeListChatModel
- **WHEN** a test instantiates `Researcher(llm=FakeListChatModel(responses=["mocked output"]), config=cfg)`
- **THEN** `Researcher.run(topic="X")` returns a `ResearchNotes` parsed from the fake response with zero HTTP calls

### Requirement: Retry handled by LangChain / Ollama daemon
The system SHALL NOT implement custom retry logic (no `tenacity` wrapping LLM calls). LangChain's `BaseChatModel` handles transient failures via its built-in `with_retry()` method when needed. Retry settings (max attempts, wait) are configured via `llm.with_retry(stop_after_attempt=N)` in `LLMFactory` if `config.model.max_retries > 0`.

#### Scenario: Retry configuration respected
- **WHEN** `config.model.max_retries = 3`
- **THEN** `LLMFactory.from_config` wraps the returned model with `.with_retry(stop_after_attempt=3)` before returning
