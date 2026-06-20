## ADDED Requirements

### Requirement: App shell provides themed layout with sidebar navigation
The system SHALL provide a React TypeScript app shell using shadcn/ui components with a dark theme, sidebar navigation, and main content area.

#### Scenario: App loads with dark theme by default
- **WHEN** the user opens the UI in a browser
- **THEN** the app SHALL render with a dark theme using shadcn/ui's dark mode CSS variables and Tailwind dark classes

#### Scenario: Sidebar navigation shows available views
- **WHEN** the app loads
- **THEN** the sidebar SHALL display navigation links for "Dashboard" and "Pipeline" views with appropriate icons

#### Scenario: Layout is responsive to viewport
- **WHEN** the viewport width is below 768px
- **THEN** the sidebar SHALL collapse to an icon-only mode with a toggle button

### Requirement: Socket.IO client connects and manages connection state
The system SHALL establish and maintain a Socket.IO client connection to the Python backend, with visual connection status feedback.

#### Scenario: Client connects on app load
- **WHEN** the app mounts
- **THEN** the Socket.IO client SHALL connect to the configured server URL (default `ws://localhost:4000`) and display a green "Connected" indicator in the header

#### Scenario: Connection loss shows reconnecting state
- **WHEN** the Socket.IO connection drops
- **THEN** the header SHALL display a yellow "Reconnecting..." indicator and the client SHALL attempt automatic reconnection

#### Scenario: Connection failure shows disconnected state
- **WHEN** the Socket.IO client fails to connect after retries
- **THEN** the header SHALL display a red "Disconnected" indicator with a manual "Retry" button

### Requirement: Global state management for pipeline events
The system SHALL maintain a global state store (React Context + useReducer) that aggregates all Socket.IO events into a normalized state tree.

#### Scenario: Events are dispatched to global state on arrival
- **WHEN** a Socket.IO event (`pipeline:start`, `agent:start`, `agent:complete`, etc.) arrives
- **THEN** the event SHALL be dispatched to the global reducer, updating the state tree for the corresponding `run_id`

#### Scenario: State provides typed access to run and agent data
- **WHEN** a component accesses pipeline state via the `usePipelineContext()` hook
- **THEN** the hook SHALL return typed data including `runs`, `activeRunId`, and per-run agent states

### Requirement: Vite dev server with HMR and proxy
The system SHALL use Vite as the build tool with Hot Module Replacement and a proxy to the Socket.IO server.

#### Scenario: Dev server starts with HMR
- **WHEN** the developer runs `npm run dev` in the `ui/` directory
- **THEN** Vite SHALL start a dev server on port 5173 with HMR enabled

#### Scenario: Production build generates static assets
- **WHEN** the developer runs `npm run build` in the `ui/` directory
- **THEN** Vite SHALL produce optimized static assets in `ui/dist/`

### Requirement: Routing between dashboard and pipeline views
The system SHALL use React Router for client-side navigation between the dashboard and individual pipeline run views.

#### Scenario: Root path shows dashboard
- **WHEN** the user navigates to `/`
- **THEN** the dashboard view SHALL render showing all pipeline runs

#### Scenario: Run path shows flow graph
- **WHEN** the user navigates to `/run/:runId`
- **THEN** the flow graph view SHALL render for the specified run ID with the detail panel available
