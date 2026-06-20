## Why

The agentflow pipeline runs headlessly in the terminal with only a spinner and log lines for feedback. Developers and operators have no way to visually observe which agents are active, what prompts are being processed, the thinking/reasoning flow between agents, or the model being used — making debugging and understanding multi-agent behavior difficult.

A real-time visual dashboard would dramatically improve observability, enabling users to watch the full agent orchestration lifecycle as it happens.

## What Changes

- Add a React TypeScript frontend application (`ui/`) with shadcn/ui component library and ReactFlow for graph visualization
- Implement a Socket.IO server layer that emits real-time pipeline events (agent start, prompt, thinking, completion, errors)
- Instrument the existing Python pipeline to emit events via Socket.IO as agents execute
- Display interactive node-graph of the pipeline topology showing live agent states
- Show per-agent detail panels: current prompt, model name, thinking/reasoning output, conversation history
- Provide a modern dark-themed UI with animated transitions between agent states

## Capabilities

### New Capabilities
- `realtime-event-bus`: Socket.IO server bridging Python pipeline events to the browser client
- `agent-flow-graph`: ReactFlow-based interactive directed graph showing pipeline topology and live execution state
- `agent-detail-panel`: Side panel displaying per-agent prompt, model, thinking output, and conversation log
- `pipeline-dashboard`: Top-level dashboard page aggregating pipeline runs, status, and timing metrics
- `ui-shell`: React TypeScript app shell with shadcn/ui theming, layout, routing, and Socket.IO client connection

### Modified Capabilities
<!-- No existing specs to modify -->

## Impact

- **New dependency**: React 18+, TypeScript, Vite, shadcn/ui, ReactFlow, socket.io-client (frontend); python-socketio, uvicorn (backend)
- **Code changes**: `src/orchestrator.py` and `src/agents/base.py` need event emission hooks
- **Infrastructure**: New `ui/` directory for the frontend app; new `src/server/` for the Socket.IO server
- **APIs**: WebSocket event protocol between Python backend and React frontend
- **Build**: New npm scripts for frontend dev/build; updated Makefile targets
