## 1. Python Event Infrastructure

- [x] 1.1 Create `src/server/__init__.py` module
- [x] 1.2 Implement `EventBus` singleton class with `emit()`, `on()`, and `listeners` in `src/server/event_bus.py`
- [x] 1.3 Define event dataclasses (`PipelineStartEvent`, `AgentStartEvent`, `AgentThinkingEvent`, `AgentCompleteEvent`, `AgentErrorEvent`, `PipelineCompleteEvent`) in `src/server/events.py`
- [x] 1.4 Instrument `src/agents/base.py` `Agent.run()` to emit `agent:start`, `agent:complete`, and `agent:error` events via EventBus
- [x] 1.5 Instrument `src/orchestrator.py` to emit `pipeline:start` and `pipeline:complete` events via EventBus
- [x] 1.6 Add `agent:thinking` event emission with 100ms throttling in `Agent.run()` streaming path
- [x] 1.7 Make event emission fire-and-forget (no-op if no listeners registered)
- [x] 1.8 Write unit tests for EventBus singleton, event emission, and throttling

## 2. Socket.IO Server

- [x] 2.1 Add `python-socketio[asyncio]` and `uvicorn` to `pyproject.toml` dev dependencies
- [x] 2.2 Create Socket.IO ASGI server in `src/server/socketio_server.py` that subscribes to EventBus
- [x] 2.3 Implement room-based event broadcasting (one room per `run_id`)
- [x] 2.4 Implement `pipeline:state` snapshot on client reconnection
- [x] 2.5 Add CORS configuration for local development (allow `localhost:5173`)
- [x] 2.6 Create `src/server/cli.py` with Typer command to start the Socket.IO server on configurable port (default 4000)
- [x] 2.7 Wire EventBus → Socket.IO bridge: strip `<think>` tags from thinking events before broadcast
- [x] 2.8 Write integration tests for Socket.IO server connection, event broadcast, and reconnection

## 3. Frontend Project Scaffold

- [x] 3.1 Initialize `ui/` directory with Vite + React 18 + TypeScript (strict mode)
- [x] 3.2 Install and configure Tailwind CSS v4 in `ui/`
- [x] 3.3 Initialize shadcn/ui with dark theme defaults
- [x] 3.4 Install ReactFlow (`@xyflow/react`) dependency
- [x] 3.5 Install `socket.io-client` dependency
- [x] 3.6 Install `react-router-dom` for client-side routing
- [x] 3.7 Configure Vite proxy for Socket.IO server (`/socket.io` → `localhost:4000`)
- [x] 3.8 Add `ui/.gitignore`, `ui/tsconfig.json`, and ESLint config

## 4. Socket.IO Client & Global State

- [x] 4.1 Create `ui/src/lib/socket.ts` — Socket.IO client singleton with connection management
- [x] 4.2 Create `ui/src/types/events.ts` — TypeScript interfaces for all pipeline/agent events matching Python dataclasses
- [x] 4.3 Create `ui/src/store/pipeline-context.tsx` — React Context + useReducer for global pipeline state
- [x] 4.4 Implement event dispatcher that maps Socket.IO events to reducer actions
- [x] 4.5 Create `usePipelineContext()` hook with typed access to `runs`, `activeRunId`, per-agent states
- [x] 4.6 Handle connection state (connected/reconnecting/disconnected) in the store
- [ ] 4.7 Write unit tests for reducer logic and event dispatching

## 5. App Shell & Layout

- [x] 5.1 Create `ui/src/App.tsx` with React Router routes (`/` → Dashboard, `/run/:runId` → FlowGraph)
- [x] 5.2 Create `ui/src/components/layout/Sidebar.tsx` using shadcn/ui NavigationMenu with Dashboard and Pipeline links
- [x] 5.3 Create `ui/src/components/layout/Header.tsx` with app title and Socket.IO connection status indicator (green/yellow/red badge)
- [x] 5.4 Create `ui/src/components/layout/AppShell.tsx` composing Sidebar + Header + main content area
- [x] 5.5 Configure dark theme CSS variables in `ui/src/index.css` for shadcn/ui
- [x] 5.6 Add sidebar collapse behavior for viewports below 768px

## 6. Pipeline Dashboard View

- [x] 6.1 Create `ui/src/pages/DashboardPage.tsx` listing all pipeline runs
- [x] 6.2 Create `ui/src/components/dashboard/RunCard.tsx` using shadcn/ui Card showing topic, model, status badge, elapsed time
- [x] 6.3 Add status badges using shadcn/ui Badge component (Running=blue, Completed=green, Failed=red)
- [x] 6.4 Show current stage name and progress indicator for active runs
- [x] 6.5 Add click handler on RunCard to navigate to `/run/:runId`
- [x] 6.6 Implement auto-prepend of new runs with highlight animation on `pipeline:start` event
- [x] 6.7 Create `ui/src/components/dashboard/TimingChart.tsx` — horizontal bar chart of per-stage average durations

## 7. ReactFlow Agent Graph

- [x] 7.1 Create `ui/src/pages/FlowGraphPage.tsx` with ReactFlow canvas and detail panel layout
- [x] 7.2 Create `ui/src/components/flow/AgentNode.tsx` — custom ReactFlow node component displaying agent name, model, status, elapsed time
- [x] 7.3 Implement node visual states: idle (gray), active (blue pulsing), completed (green checkmark), error (red)
- [x] 7.4 Create `ui/src/components/flow/AnimatedEdge.tsx` — custom ReactFlow edge with animated dashes for active flow
- [x] 7.5 Implement graph layout: horizontal left-to-right arrangement of pipeline stages (researcher → synthesizer → critic → writer)
- [x] 7.6 Add critic retry loop edge: conditional edge from critic back to synthesizer with retry count label
- [x] 7.7 Wire ReactFlow node states to Socket.IO events (agent:start → active, agent:complete → completed, etc.)
- [x] 7.8 Add ReactFlow Controls component (zoom, pan, fit-to-view)
- [x] 7.9 Implement animated edge transitions on state changes (dashed → solid on completion)

## 8. Agent Detail Panel

- [x] 8.1 Create `ui/src/components/detail/DetailPanel.tsx` — resizable right-side panel (300px–800px) with drag handle
- [x] 8.2 Create `ui/src/components/detail/AgentHeader.tsx` — agent name, model badge, status indicator
- [x] 8.3 Create `ui/src/components/detail/PromptView.tsx` — scrollable syntax-highlighted display of the agent's prompt text
- [x] 8.4 Create `ui/src/components/detail/ThinkingView.tsx` — streaming typewriter display of agent thinking output with auto-scroll
- [x] 8.5 Make ThinkingView collapsible after agent completion with token count label
- [x] 8.6 Create `ui/src/components/detail/ConversationLog.tsx` — chat-like display of input/output pairs with timestamps
- [x] 8.7 Add typing indicator animation for active agent's pending output
- [x] 8.8 Create `ui/src/components/detail/CriticFeedback.tsx` — score display, approval badge, rationale, and issues list
- [x] 8.9 Wire detail panel open/close to ReactFlow node selection (click node → open, click canvas → close)
- [x] 8.10 Add slide-in/slide-out animation for panel open/close

## 9. Build & Integration

- [x] 9.1 Add `make ui-install` target to install frontend dependencies
- [x] 9.2 Add `make ui-dev` target to start Vite dev server
- [x] 9.3 Add `make ui-build` target for production frontend build
- [x] 9.4 Add `make server` target to start Socket.IO server
- [x] 9.5 Add `make ui` target that starts both Socket.IO server and Vite dev server concurrently
- [x] 9.6 Update `README.md` with UI setup and usage instructions
- [x] 9.7 Add `ui/` to workspace `.gitignore` for `node_modules/` and `dist/`

## 10. Testing & Polish

- [x] 10.1 Write Vitest unit tests for reducer, event dispatcher, and Socket.IO client wrapper
- [x] 10.2 Write Vitest component tests for AgentNode, DetailPanel, and RunCard
- [x] 10.3 Write Python integration test: pipeline emits events → Socket.IO server broadcasts → verify event shape
- [ ] 10.4 End-to-end smoke test: start server, run pipeline, verify UI receives all stage events
- [x] 10.5 Add loading skeleton states for dashboard and detail panel using shadcn/ui Skeleton
- [x] 10.6 Verify dark theme contrast ratios meet WCAG AA for all text elements
