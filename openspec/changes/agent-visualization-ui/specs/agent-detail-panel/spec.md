## ADDED Requirements

### Requirement: Detail panel displays agent prompt
The system SHALL provide a side panel that displays the full prompt text sent to the currently selected agent.

#### Scenario: Prompt text shown when agent node is selected
- **WHEN** the user clicks on an agent node in the ReactFlow graph
- **THEN** the detail panel SHALL open on the right side and display the full prompt text for that agent in a scrollable, syntax-highlighted code block

#### Scenario: Prompt updates in real time for active agent
- **WHEN** the selected agent is currently active and receives its prompt
- **THEN** the detail panel SHALL display the prompt immediately as it becomes available

### Requirement: Detail panel displays model information
The detail panel SHALL show the LLM model name and configuration for the selected agent.

#### Scenario: Model name and metadata displayed
- **WHEN** an agent node is selected
- **THEN** the panel header SHALL display the agent name, model name (e.g., "qwen3.6:27b"), and agent status badge (idle/active/completed/error)

### Requirement: Detail panel streams agent thinking output
The detail panel SHALL display the agent's intermediate reasoning/thinking output as it streams from the LLM.

#### Scenario: Thinking output streams in real time
- **WHEN** the selected agent is actively executing and `agent:thinking` events arrive
- **THEN** the panel SHALL append thinking tokens to a "Thinking" section with a typewriter animation, auto-scrolling to the latest content

#### Scenario: Thinking content is collapsible
- **WHEN** the agent completes execution
- **THEN** the thinking section SHALL be collapsible (default collapsed) with a toggle showing "Show thinking (N tokens)"

### Requirement: Detail panel shows conversation history
The detail panel SHALL display the full conversation log for the selected agent, showing the input/output pairs.

#### Scenario: Conversation log shows input and output
- **WHEN** an agent has completed execution
- **THEN** the panel SHALL display the conversation as a chat-like log with "Input" (prompt) and "Output" (agent response) messages with timestamps

#### Scenario: Conversation log highlights active exchange
- **WHEN** the agent is currently active
- **THEN** the current input SHALL be shown with an animated typing indicator for the pending output

### Requirement: Detail panel shows critic-specific feedback
When the critic agent is selected, the detail panel SHALL display scoring details and issue list.

#### Scenario: Critic score and issues displayed
- **WHEN** the critic agent node is selected after completion
- **THEN** the panel SHALL display the score (e.g., "0.88 / 1.0"), approval status, rationale, and a bulleted list of issues (if any)

### Requirement: Detail panel is resizable and dismissible
The detail panel SHALL be resizable and can be dismissed by the user.

#### Scenario: Panel resizes via drag handle
- **WHEN** the user drags the left edge of the detail panel
- **THEN** the panel width SHALL adjust between 300px and 800px

#### Scenario: Panel closes when deselected
- **WHEN** the user clicks on the canvas background (deselecting all nodes)
- **THEN** the detail panel SHALL close with a slide-out animation
