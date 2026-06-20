## ADDED Requirements

### Requirement: Async agent orchestration
The system SHALL execute Researcher, Synthesizer, Critic, and Writer agents as `async def` coroutines under a single `asyncio` event loop, with the orchestrator scheduling them via `asyncio.gather` or sequential `await` per pipeline stage.

#### Scenario: Pipeline runs end-to-end for one topic
- **WHEN** the orchestrator is invoked with a topic string and a healthy Ollama backend
- **THEN** Researcher, Synthesizer, Critic, and Writer each run exactly once in pipeline order, and a `KnowledgeBase` Pydantic model containing all sections is returned

#### Scenario: Multiple topics processed sequentially
- **WHEN** the orchestrator receives a list of topics
- **THEN** each topic flows through the full pipeline before the next topic starts, preserving deterministic ordering of output files

### Requirement: Bounded concurrency on Ollama calls
The system SHALL gate concurrent calls to the Ollama backend with an `asyncio.Semaphore` whose capacity is read from `SwarmConfig.runtime.max_concurrent_calls` (default 1).

#### Scenario: Concurrent call cap is enforced
- **WHEN** `max_concurrent_calls=1` and two agents attempt to call the adapter simultaneously
- **THEN** the second call MUST block until the first completes before issuing its HTTP request

### Requirement: Critic-driven regeneration loop
The system SHALL re-invoke Synthesizer (then Critic) when `CriticReport.score < swarm.critic.threshold` and the current retry count is less than `swarm.critic.max_retries`. The latest `CriticReport.issues` MUST be appended to the Synthesizer's input context on each retry.

#### Scenario: Low-quality output triggers regeneration
- **WHEN** the Critic returns `score=0.5` with `threshold=0.75` and `max_retries=2`
- **THEN** Synthesizer is invoked again with the Critic's issues injected, and the cycle repeats up to 2 additional times

#### Scenario: Max retries respected
- **WHEN** every Critic call returns a sub-threshold score
- **THEN** the pipeline emits the final attempt's output, logs a WARNING that quality threshold was not met, and includes the final `CriticReport` in the run result

### Requirement: Inter-agent messaging via typed queues
The system SHALL pass data between agents using `asyncio.Queue[AgentMessage]` where `AgentMessage` is a Pydantic v2 `BaseModel` with at minimum `sender: str`, `recipient: str`, `payload: dict`, `timestamp: datetime` fields.

#### Scenario: Message round-trip validates types
- **WHEN** an agent puts a message lacking a required field onto the queue
- **THEN** Pydantic validation raises before the recipient consumes the message

### Requirement: Agent registry and factory
The system SHALL maintain a module-level `AGENT_REGISTRY: dict[str, type[Agent]]` populated by the decorator `@register_agent(name)`. `AgentFactory.build(name, adapter, config) -> Agent` MUST instantiate registered agents and raise `UnknownAgentError` for unregistered names.

#### Scenario: Decorator registers agent
- **WHEN** a new class is defined with `@register_agent("editor")` and the module is imported
- **THEN** `AGENT_REGISTRY["editor"]` equals that class

#### Scenario: Third-party plugin discovered via entry points
- **WHEN** an installed distribution declares an entry point under group `agentflow.agents` named `translator`
- **THEN** on startup `AGENT_REGISTRY["translator"]` is populated from that entry point without manual import

### Requirement: Adapter Protocol contract
The system SHALL define `ModelAdapter` as a `typing.Protocol` with at minimum `generate`, `stream`, `chat`, `health_check`, `list_models` async methods. Any class satisfying the Protocol MUST be usable wherever an adapter is expected. The orchestrator MUST NOT import any concrete adapter class directly; it accepts a `ModelAdapter` instance from the container.

#### Scenario: Protocol-compatible test double works
- **WHEN** an `InMemoryAdapter` implementing the Protocol is injected into the orchestrator
- **THEN** the full pipeline runs against canned responses with zero HTTP calls

### Requirement: LangGraph StateGraph pipeline executor
The system SHALL implement the pipeline as a LangGraph `StateGraph[SwarmState]` where each agent is a node and routing between nodes uses `add_edge` / `add_conditional_edges`. The graph MUST be compiled once per run via `PipelineBuilder.build(config, registry)` and invoked with `await graph.ainvoke(initial_state)`.

#### Scenario: Conditional Critic routing
- **WHEN** the `critic_node` returns `critic_report.approved=False` with `retry_count < max_retries`
- **THEN** the `_quality_gate` routing function returns `"synthesizer"`, causing LangGraph to re-invoke the synthesizer node with critique appended to `critique_history`

#### Scenario: Custom graph via config
- **WHEN** `config.pipeline.stages` adds an `editor` stage after `synthesizer`
- **THEN** `PipelineBuilder.build` constructs a graph with an `editor` node between `synthesizer` and `critic`, resolved from registry

### Requirement: Graceful cancellation
The system SHALL respond to `KeyboardInterrupt` / `asyncio.CancelledError` by cancelling outstanding agent tasks, closing the `httpx.AsyncClient`, and exiting with status code `130`.

#### Scenario: User presses Ctrl+C mid-generation
- **WHEN** the user sends SIGINT while a Researcher call is streaming
- **THEN** the HTTP stream is aborted, no partial KB file is written, and the process exits with code 130
