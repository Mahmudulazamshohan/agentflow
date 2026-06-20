## ADDED Requirements

### Requirement: EventBus singleton emits structured pipeline events
The system SHALL provide an `EventBus` singleton class that accepts event emissions from the agent pipeline and forwards them to all registered listeners (including Socket.IO transport).

#### Scenario: EventBus emits agent:start event when agent begins
- **WHEN** an agent's `run()` method is invoked
- **THEN** the EventBus SHALL emit an `agent:start` event containing `agent_name`, `model_name`, `prompt_text`, `run_id`, and `timestamp`

#### Scenario: EventBus emits agent:complete event when agent finishes
- **WHEN** an agent's `run()` method completes successfully
- **THEN** the EventBus SHALL emit an `agent:complete` event containing `agent_name`, `output_summary`, `duration_ms`, `run_id`, and `timestamp`

#### Scenario: EventBus emits agent:error event on failure
- **WHEN** an agent's `run()` method raises an exception
- **THEN** the EventBus SHALL emit an `agent:error` event containing `agent_name`, `error_message`, `error_type`, `run_id`, and `timestamp`

#### Scenario: EventBus emits pipeline:start event
- **WHEN** the orchestrator begins a pipeline run
- **THEN** the EventBus SHALL emit a `pipeline:start` event containing `run_id`, `topic`, `model_name`, `pipeline_stages`, and `timestamp`

#### Scenario: EventBus emits pipeline:complete event
- **WHEN** the orchestrator completes the full pipeline
- **THEN** the EventBus SHALL emit a `pipeline:complete` event containing `run_id`, `output_path`, `total_duration_ms`, and `timestamp`

### Requirement: Socket.IO server bridges EventBus to browser clients
The system SHALL run a Socket.IO server (via `python-socketio` + `uvicorn`) that subscribes to the EventBus and broadcasts events to connected browser clients.

#### Scenario: Server starts on configured port
- **WHEN** the user runs the Socket.IO server
- **THEN** the server SHALL bind to port 4000 (configurable via `AGENTFLOW_UI_PORT` env var) and accept WebSocket connections

#### Scenario: Server broadcasts events to all connected clients
- **WHEN** the EventBus emits any pipeline or agent event
- **THEN** the Socket.IO server SHALL broadcast the event to all connected clients in the corresponding `run_id` room

#### Scenario: Server handles client reconnection
- **WHEN** a client disconnects and reconnects
- **THEN** the server SHALL re-add the client to the appropriate room and send a `pipeline:state` snapshot of the current run state

### Requirement: Event emission is opt-in and non-blocking
The system SHALL NOT require the Socket.IO server to be running for the CLI to function. Event emission SHALL be fire-and-forget.

#### Scenario: CLI works without Socket.IO server
- **WHEN** the pipeline runs and no Socket.IO server is listening
- **THEN** the EventBus SHALL silently discard events without errors or delays

#### Scenario: Event emission does not block agent execution
- **WHEN** an event is emitted during agent execution
- **THEN** the emission SHALL complete asynchronously and SHALL NOT add more than 1ms latency to agent execution

### Requirement: Agent thinking events stream intermediate output
The system SHALL emit `agent:thinking` events that stream intermediate LLM output tokens during agent execution.

#### Scenario: Thinking events are throttled
- **WHEN** the LLM produces streaming tokens
- **THEN** `agent:thinking` events SHALL be emitted at most once per 100ms, batching accumulated tokens

#### Scenario: Thinking tags are stripped from events
- **WHEN** the LLM output contains `<think>...</think>` tags
- **THEN** the `agent:thinking` event SHALL separate thinking content from response content
