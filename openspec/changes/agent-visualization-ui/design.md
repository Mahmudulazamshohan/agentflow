## Context

Agentflow is a Python-based multi-agent knowledge-base generator that orchestrates 4 LLM agents (researcher → synthesizer → critic → writer) via LangGraph. Currently, execution visibility is limited to a Rich spinner and loguru log lines in the terminal. There is no visual interface to observe agent orchestration in real time.

The existing pipeline already has well-defined stages with clear boundaries (`src/pipeline/builder.py` compiles a LangGraph StateGraph, `src/agents/base.py` provides the `Agent.run()` lifecycle). This makes it straightforward to instrument event emission at agent boundaries without changing core logic.

## Goals / Non-Goals

**Goals:**
- Provide a real-time visual dashboard showing the agent pipeline graph with live execution state
- Display per-agent details: current prompt, model name, thinking/reasoning, and conversation history
- Use ReactFlow for the directed-graph visualization of pipeline topology
- Use shadcn/ui for a modern, cohesive component library
- Use Socket.IO for bidirectional real-time communication
- Keep the UI decoupled — the Python backend emits events; the frontend consumes them
- Support multiple concurrent pipeline runs

**Non-Goals:**
- Editing or triggering pipelines from the UI (read-only observation for v1)
- User authentication or multi-tenant access control
- Persisting historical pipeline runs to a database (in-memory only for v1)
- Mobile-responsive layout (desktop-first)
- Replacing the CLI — the UI is an optional companion

## Decisions

### 1. Frontend Stack: React 18 + TypeScript + Vite

**Decision**: Use Vite as the bundler, React 18 with TypeScript strict mode.

**Rationale**: Vite provides fast HMR for development, React 18 offers concurrent rendering for smooth UI updates during high-frequency Socket.IO events. TypeScript ensures type safety across the event protocol.

**Alternatives considered**:
- Next.js: Adds SSR complexity unnecessary for a real-time dashboard
- Vue/Svelte: Smaller ecosystem for flow visualization libraries

### 2. Component Library: shadcn/ui + Tailwind CSS

**Decision**: Use shadcn/ui (copy-paste components) with Tailwind CSS for styling.

**Rationale**: shadcn/ui provides high-quality, accessible, customizable components without the bundle weight of a full library. Dark theme support is built-in. Components are owned (not a dependency), allowing full customization.

**Alternatives considered**:
- Material UI: Heavy bundle, opinionated styling harder to customize
- Radix Primitives alone: More work to style from scratch

### 3. Graph Visualization: ReactFlow

**Decision**: Use ReactFlow (https://reactflow.dev/) for the pipeline topology graph.

**Rationale**: ReactFlow is purpose-built for node-based UIs in React. It supports custom nodes, animated edges, viewport controls, and handles real-time updates efficiently. The library is well-maintained (20k+ GitHub stars) and has first-class TypeScript support.

**Alternatives considered**:
- D3.js: Lower-level, more work for interactive node graphs
- vis.js: Less React-native, heavier integration
- Cytoscape.js: Better for analysis than interactive flow UIs

### 4. Real-time Transport: Socket.IO

**Decision**: Use Socket.IO (python-socketio server, socket.io-client in React) for real-time events.

**Rationale**: Socket.IO provides automatic reconnection, room-based namespacing (one room per pipeline run), fallback transport, and a well-tested protocol. The Python server (`python-socketio` with `uvicorn`) integrates cleanly with the async pipeline.

**Alternatives considered**:
- Raw WebSockets: No reconnection, no rooms, more boilerplate
- Server-Sent Events: Unidirectional, no client-to-server capability for future features
- gRPC streaming: Overkill for browser client, requires protobuf tooling

### 5. Event Architecture: Emit from Agent Base Class

**Decision**: Instrument `src/agents/base.py` `Agent.run()` to emit structured events at lifecycle boundaries. Add a global `EventBus` singleton that the Socket.IO server subscribes to.

**Rationale**: Centralizing emission in the base class ensures all agents automatically emit events without per-agent changes. The EventBus decouples the pipeline from the transport layer.

**Events emitted**:
- `pipeline:start` — pipeline initiated with topic and config
- `agent:start` — agent begins execution (name, model, prompt)
- `agent:thinking` — intermediate reasoning/streaming tokens
- `agent:complete` — agent finished (output summary, duration)
- `agent:error` — agent failed (error details)
- `pipeline:complete` — all stages done (final output path)

### 6. Server Architecture: Separate Uvicorn Process

**Decision**: Run the Socket.IO server as a separate process (`src/server/`) that the pipeline publishes events to, rather than embedding it in the CLI process.

**Rationale**: Keeps the CLI lightweight, allows the UI server to persist across multiple pipeline runs, and enables multiple CLI invocations to publish to the same dashboard.

**Communication**: The pipeline CLI connects to the event server as a Socket.IO client (if running) and emits events. If the server is not running, events are silently dropped (no-op).

### 7. UI Layout: Three-Panel Design

**Decision**: 
- **Left**: Pipeline list / run selector
- **Center**: ReactFlow graph with animated nodes showing agent states  
- **Right**: Detail panel (prompt, model, thinking, conversation log)

**Rationale**: Standard IDE-like layout familiar to developers. The graph is the primary focus with context panels on the sides.

## Risks / Trade-offs

- **[High-frequency events may overwhelm the UI]** → Batch/throttle Socket.IO events client-side (requestAnimationFrame debouncing); limit `agent:thinking` events to 1 per 100ms
- **[ReactFlow performance with many nodes]** → Pipeline graphs are small (4-10 nodes) so this is unlikely; if needed, use ReactFlow's viewport culling
- **[Socket.IO server adds operational complexity]** → Make it optional; CLI works without it. Provide a `make ui` command to start both
- **[Event schema drift between Python and TypeScript]** → Define a shared event schema in `openspec/` and generate TypeScript types from it; enforce with tests
- **[Qwen3/other models emit <think> tags in streaming]** → Strip thinking tags before emitting `agent:thinking` events to the UI; display raw thinking in a collapsible section

## Migration Plan

1. Add `python-socketio[asyncio]` and `uvicorn` to Python dev dependencies
2. Create `src/server/` with Socket.IO server and EventBus
3. Instrument `src/agents/base.py` with conditional event emission
4. Scaffold `ui/` with Vite + React + TypeScript
5. Install shadcn/ui and ReactFlow in `ui/`
6. Build UI components incrementally (shell → graph → panels)
7. Add `make ui` target to start both the Socket.IO server and Vite dev server
8. No breaking changes to existing CLI behavior — event emission is opt-in

## Open Questions

- Should the UI support replaying completed pipeline runs, or only live observation?
- What port should the Socket.IO server bind to? (Default: 4000)
- Should `agent:thinking` stream raw LLM tokens or only completed reasoning blocks?
