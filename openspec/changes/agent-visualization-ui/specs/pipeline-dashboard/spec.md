## ADDED Requirements

### Requirement: Dashboard displays list of pipeline runs
The system SHALL provide a dashboard page that lists all pipeline runs (current and recent) with their status, topic, model, and timing.

#### Scenario: Active pipeline run shown with live status
- **WHEN** a pipeline is currently executing
- **THEN** the dashboard SHALL display the run with a "Running" badge, the topic name, model name, elapsed time, and current stage name

#### Scenario: Completed pipeline runs shown with summary
- **WHEN** a pipeline run has completed
- **THEN** the dashboard SHALL display the run with a "Completed" badge, topic, model, total duration, critic score, and output file path

#### Scenario: Failed pipeline runs shown with error
- **WHEN** a pipeline run has failed
- **THEN** the dashboard SHALL display the run with a "Failed" badge, the stage that failed, and a truncated error message

### Requirement: Dashboard shows aggregate timing metrics
The dashboard SHALL display timing metrics per agent stage across all visible runs.

#### Scenario: Per-stage duration bars displayed
- **WHEN** at least one completed run exists
- **THEN** the dashboard SHALL show a horizontal bar chart with each stage's average duration

### Requirement: Dashboard allows selecting a run for detail view
The dashboard SHALL allow the user to click a run to navigate to the full graph + detail view.

#### Scenario: Clicking a run opens the flow graph
- **WHEN** the user clicks on a pipeline run entry
- **THEN** the view SHALL transition to the ReactFlow graph view for that specific run, showing all agent nodes and their states

### Requirement: Dashboard auto-updates when new runs start
The dashboard SHALL automatically update when a new pipeline run begins or an existing run's status changes.

#### Scenario: New run appears without page refresh
- **WHEN** a new `pipeline:start` event arrives via Socket.IO
- **THEN** the dashboard list SHALL prepend the new run at the top with a brief highlight animation

#### Scenario: Run status updates in real time
- **WHEN** an agent in a listed run completes or fails
- **THEN** the run's status, current stage, and elapsed time SHALL update without a page refresh
