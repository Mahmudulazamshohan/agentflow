## ADDED Requirements

### Requirement: ReactFlow graph renders pipeline topology
The system SHALL display the agent pipeline as a directed graph using ReactFlow, with each agent represented as a custom node and edges showing the execution flow.

#### Scenario: Graph renders all pipeline stages as nodes
- **WHEN** the dashboard receives a `pipeline:start` event with `pipeline_stages`
- **THEN** the ReactFlow canvas SHALL render one custom node per stage (researcher, synthesizer, critic, writer) arranged in a left-to-right horizontal layout with directed edges between them

#### Scenario: Graph updates node state in real time
- **WHEN** an `agent:start` event is received for an agent
- **THEN** the corresponding node SHALL transition to an "active" visual state with a pulsing animation and highlight border

#### Scenario: Graph shows completed nodes
- **WHEN** an `agent:complete` event is received for an agent
- **THEN** the corresponding node SHALL transition to a "completed" visual state with a success indicator (green checkmark) and display the duration

#### Scenario: Graph shows error nodes
- **WHEN** an `agent:error` event is received for an agent
- **THEN** the corresponding node SHALL transition to an "error" visual state with a red error indicator

### Requirement: Custom agent nodes display contextual information
Each agent node in the ReactFlow graph SHALL display the agent name, current status, model name, and execution duration.

#### Scenario: Active node shows model and elapsed time
- **WHEN** an agent node is in "active" state
- **THEN** the node SHALL display the agent name, model name (e.g., "qwen3.6:27b"), and a live elapsed timer

#### Scenario: Completed node shows duration and score
- **WHEN** a critic agent node completes
- **THEN** the node SHALL display the critic score and approval status alongside the duration

### Requirement: Animated edges show data flow direction
The edges between nodes SHALL animate to indicate the direction of data flow and current execution progress.

#### Scenario: Active edge animates between current and next stage
- **WHEN** an agent is actively executing
- **THEN** the edge leading into that agent's node SHALL display an animated dashed line indicating data flow

#### Scenario: Completed edges show solid connection
- **WHEN** an agent completes and the next agent starts
- **THEN** the edge between them SHALL transition to a solid line with a completion indicator

### Requirement: Graph supports critic retry loop visualization
The graph SHALL correctly display the critic's conditional retry edge back to the synthesizer.

#### Scenario: Retry edge appears when critic rejects
- **WHEN** an `agent:complete` event from the critic indicates `approved=false`
- **THEN** a highlighted retry edge SHALL appear from the critic node back to the synthesizer node, and the retry count SHALL increment on the edge label

### Requirement: Graph viewport controls
The ReactFlow canvas SHALL provide standard viewport controls for zoom, pan, and fit-to-view.

#### Scenario: User can zoom and pan the graph
- **WHEN** the user scrolls or drags on the canvas
- **THEN** the graph SHALL zoom in/out or pan accordingly

#### Scenario: Fit-to-view button centers the graph
- **WHEN** the user clicks the fit-to-view control
- **THEN** the viewport SHALL adjust to show all nodes centered in the available space
