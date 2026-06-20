import { createContext, useContext, useReducer, useEffect, useRef, type ReactNode } from 'react'
import { connectSocket, disconnectSocket, getSocket } from '@/lib/socket'
import apiClient from '@/lib/api-client'
import { useDeleteRunMutation } from '@/hooks/use-api'
import type {
  PipelineRun,
  AgentStartEvent,
  AgentCompleteEvent,
  AgentErrorEvent,
  AgentThinkingEvent,
  PipelineStartEvent,
  PipelineCompleteEvent,
  PipelineStateSnapshot,
} from '@/types/events'

type ConnectionStatus = 'connected' | 'reconnecting' | 'disconnected'

interface PipelineState {
  runs: Record<string, PipelineRun>
  activeRunId: string | null
  connectionStatus: ConnectionStatus
}

type PipelineAction =
  | { type: 'PIPELINE_START'; payload: PipelineStartEvent }
  | { type: 'PIPELINE_COMPLETE'; payload: PipelineCompleteEvent }
  | { type: 'AGENT_START'; payload: AgentStartEvent }
  | { type: 'AGENT_COMPLETE'; payload: AgentCompleteEvent }
  | { type: 'AGENT_ERROR'; payload: AgentErrorEvent }
  | { type: 'AGENT_THINKING'; payload: AgentThinkingEvent }
  | { type: 'CONNECTION_CHANGE'; payload: ConnectionStatus }
  | { type: 'SET_ACTIVE_RUN'; payload: string | null }
  | { type: 'RESTORE_RUN'; payload: PipelineStateSnapshot }
  | { type: 'SYNC_SERVER_RUNS'; payload: PipelineStateSnapshot[] }
  | { type: 'DELETE_RUN'; payload: string }

const initialState: PipelineState = {
  runs: {},
  activeRunId: null,
  connectionStatus: 'disconnected',
}

function pipelineReducer(state: PipelineState, action: PipelineAction): PipelineState {
  switch (action.type) {
    case 'PIPELINE_START': {
      const { run_id, topic, model_name, pipeline_stages, timestamp } = action.payload
      const agents: PipelineRun['agents'] = {}
      for (const stage of pipeline_stages) {
        agents[stage] = { name: stage, status: 'idle', thinking: [] }
      }
      return {
        ...state,
        activeRunId: run_id,
        runs: {
          ...state.runs,
          [run_id]: {
            run_id,
            topic,
            model_name,
            status: 'running',
            pipeline_stages,
            agents,
            startTime: timestamp,
          },
        },
      }
    }
    case 'PIPELINE_COMPLETE': {
      const { run_id, output_path, total_duration_ms, status, error } = action.payload
      const run = state.runs[run_id]
      if (!run) return state
      const updatedAgents = { ...run.agents }
      if (status === 'failed') {
        for (const [name, agent] of Object.entries(updatedAgents)) {
          if (agent.status === 'active') {
            updatedAgents[name] = { ...agent, status: 'error', error: error || 'Pipeline failed' }
          }
        }
      }
      return {
        ...state,
        runs: {
          ...state.runs,
          [run_id]: {
            ...run,
            status:
              status === 'failed' ? 'failed' : status === 'cancelled' ? 'cancelled' : 'completed',
            output_path,
            total_duration_ms,
            error,
            agents: updatedAgents,
          },
        },
      }
    }
    case 'AGENT_START': {
      const { run_id, agent_name, prompt_text, timestamp, model_name, tools, thinking_enabled } =
        action.payload
      const run = state.runs[run_id]
      if (!run) return state

      const updatedAgents = { ...run.agents }
      const stages = run.pipeline_stages || []
      const idx = stages.indexOf(agent_name)
      if (idx !== -1) {
        for (let i = idx + 1; i < stages.length; i++) {
          const dsName = stages[i]
          if (updatedAgents[dsName]) {
            updatedAgents[dsName] = {
              name: dsName,
              status: 'idle',
              thinking: [],
              startTime: undefined,
              prompt_text: undefined,
              output_summary: undefined,
              duration_ms: undefined,
              error: undefined,
              tools: undefined,
              thinking_enabled: undefined,
            }
          }
        }
      }

      return {
        ...state,
        runs: {
          ...state.runs,
          [run_id]: {
            ...run,
            agents: {
              ...updatedAgents,
              [agent_name]: {
                ...run.agents[agent_name],
                name: agent_name,
                status: 'active',
                startTime: timestamp,
                prompt_text,
                thinking: [],
                model_name,
                tools,
                thinking_enabled,
                output_summary: undefined,
                duration_ms: undefined,
                error: undefined,
              },
            },
          },
        },
      }
    }
    case 'AGENT_COMPLETE': {
      const { run_id, agent_name, output_summary, duration_ms } = action.payload
      const run = state.runs[run_id]
      if (!run) return state
      return {
        ...state,
        runs: {
          ...state.runs,
          [run_id]: {
            ...run,
            agents: {
              ...run.agents,
              [agent_name]: {
                ...run.agents[agent_name],
                name: agent_name,
                status: 'completed',
                output_summary,
                duration_ms,
              },
            },
          },
        },
      }
    }
    case 'AGENT_ERROR': {
      const { run_id, agent_name, error_message } = action.payload
      const run = state.runs[run_id]
      if (!run) return state
      return {
        ...state,
        runs: {
          ...state.runs,
          [run_id]: {
            ...run,
            status: 'failed',
            agents: {
              ...run.agents,
              [agent_name]: {
                ...run.agents[agent_name],
                name: agent_name,
                status: 'error',
                error: error_message,
              },
            },
          },
        },
      }
    }
    case 'AGENT_THINKING': {
      const { run_id, agent_name, content } = action.payload
      const run = state.runs[run_id]
      if (!run) return state
      const agent = run.agents[agent_name]
      if (!agent) return state
      return {
        ...state,
        runs: {
          ...state.runs,
          [run_id]: {
            ...run,
            agents: {
              ...run.agents,
              [agent_name]: {
                ...agent,
                thinking: [...agent.thinking, content],
              },
            },
          },
        },
      }
    }
    case 'CONNECTION_CHANGE':
      return { ...state, connectionStatus: action.payload }
    case 'SET_ACTIVE_RUN':
      return { ...state, activeRunId: action.payload }
    case 'RESTORE_RUN': {
      const snap = action.payload
      const existing = state.runs[snap.run_id]
      const stages = snap.pipeline_stages ?? existing?.pipeline_stages ?? []
      const agents: PipelineRun['agents'] = {}
      for (const stage of stages) {
        const agentSnap = snap.stages?.[stage]
        const existingAgent = existing?.agents?.[stage]
        if (agentSnap) {
          const ev = agentSnap.event
          agents[stage] = {
            name: stage,
            status:
              agentSnap.status === 'idle'
                ? 'idle'
                : ev === 'agent:complete' || agentSnap.status === 'completed'
                  ? 'completed'
                  : ev === 'agent:error' || agentSnap.status === 'error'
                    ? 'error'
                    : ev === 'agent:start' ||
                        ev === 'agent:thinking' ||
                        agentSnap.status === 'active'
                      ? 'active'
                      : 'idle',
            output_summary: agentSnap.output_summary ?? existingAgent?.output_summary,
            duration_ms: agentSnap.duration_ms ?? existingAgent?.duration_ms,
            error: agentSnap.error_message ?? agentSnap.error ?? existingAgent?.error,
            thinking: agentSnap.thinking ?? existingAgent?.thinking ?? [],
            model_name: agentSnap.model_name ?? existingAgent?.model_name,
            tools: agentSnap.tools ?? existingAgent?.tools,
            startTime: agentSnap.start_time ?? agentSnap.timestamp ?? existingAgent?.startTime,
            thinking_enabled:
              (agentSnap as any).thinking_enabled ?? existingAgent?.thinking_enabled,
          }
        } else if (existingAgent) {
          agents[stage] = existingAgent
        } else {
          agents[stage] = { name: stage, status: 'idle', thinking: [] }
        }
      }
      const status =
        snap.status === 'queued'
          ? 'queued'
          : snap.status === 'completed'
            ? 'completed'
            : snap.status === 'failed'
              ? 'failed'
              : snap.status === 'cancelled'
                ? 'cancelled'
                : 'running'
      return {
        ...state,
        runs: {
          ...state.runs,
          [snap.run_id]: {
            run_id: snap.run_id,
            topic: snap.topic ?? existing?.topic ?? '',
            model_name: snap.model_name ?? existing?.model_name ?? '',
            status,
            pipeline_stages: stages,
            agents,
            startTime:
              snap.start_time ??
              snap.timestamp ??
              snap.created_at ??
              existing?.startTime ??
              new Date().toISOString(),
            total_duration_ms: snap.total_duration_ms ?? existing?.total_duration_ms,
            output_path: snap.output_path ?? existing?.output_path,
            error: snap.error ?? existing?.error,
          },
        },
      }
    }
    case 'SYNC_SERVER_RUNS': {
      const serverSnapshots = action.payload
      // Start from existing (localStorage) runs — don't wipe agent output_summary
      const merged: Record<string, PipelineRun> = { ...state.runs }

      for (const snap of serverSnapshots) {
        const existing = merged[snap.run_id]
        const stages = snap.pipeline_stages ?? existing?.pipeline_stages ?? []
        const agents: PipelineRun['agents'] = {}

        for (const stage of stages) {
          const agentSnap = snap.stages?.[stage]
          const existingAgent = existing?.agents?.[stage]
          if (agentSnap) {
            const ev = agentSnap.event
            agents[stage] = {
              name: stage,
              status:
                agentSnap.status === 'idle'
                  ? 'idle'
                  : ev === 'agent:complete' || agentSnap.status === 'completed'
                    ? 'completed'
                    : ev === 'agent:error' || agentSnap.status === 'error'
                      ? 'error'
                      : ev === 'agent:start' ||
                          ev === 'agent:thinking' ||
                          agentSnap.status === 'active'
                        ? 'active'
                        : 'idle',
              // prefer server snapshot data; fall back to preserved localStorage data
              output_summary: agentSnap.output_summary ?? existingAgent?.output_summary,
              duration_ms: agentSnap.duration_ms ?? existingAgent?.duration_ms,
              error: agentSnap.error_message ?? agentSnap.error ?? existingAgent?.error,
              thinking: agentSnap.thinking ?? existingAgent?.thinking ?? [],
              model_name: agentSnap.model_name ?? existingAgent?.model_name,
              tools: agentSnap.tools ?? existingAgent?.tools,
              startTime: agentSnap.start_time ?? agentSnap.timestamp ?? existingAgent?.startTime,
              thinking_enabled:
                (agentSnap as any).thinking_enabled ?? existingAgent?.thinking_enabled,
            }
          } else if (existingAgent) {
            // no server snapshot for this stage — keep localStorage state
            agents[stage] = existingAgent
          } else {
            agents[stage] = { name: stage, status: 'idle', thinking: [] }
          }
        }

        const status =
          snap.status === 'queued'
            ? 'queued'
            : snap.status === 'completed'
              ? 'completed'
              : snap.status === 'failed'
                ? 'failed'
                : snap.status === 'cancelled'
                  ? 'cancelled'
                  : 'running'
        merged[snap.run_id] = {
          run_id: snap.run_id,
          topic: snap.topic ?? existing?.topic ?? '',
          model_name: snap.model_name ?? existing?.model_name ?? '',
          status,
          pipeline_stages: stages,
          agents,
          startTime:
            snap.start_time ??
            snap.timestamp ??
            snap.created_at ??
            existing?.startTime ??
            new Date().toISOString(),
          total_duration_ms: snap.total_duration_ms ?? existing?.total_duration_ms,
          output_path: snap.output_path ?? existing?.output_path,
          error: snap.error ?? existing?.error,
        }
      }

      // Remove runs that no longer exist on server
      const serverIds = new Set(serverSnapshots.map((s) => s.run_id))
      for (const id of Object.keys(merged)) {
        if (!serverIds.has(id)) delete merged[id]
      }

      return { ...state, runs: merged }
    }
    case 'DELETE_RUN': {
      const { [action.payload]: _, ...remaining } = state.runs
      return {
        ...state,
        runs: remaining,
        activeRunId: state.activeRunId === action.payload ? null : state.activeRunId,
      }
    }
    default:
      return state
  }
}

// ---------------------------------------------------------------------------
// localStorage persistence helpers
// ---------------------------------------------------------------------------

const STORAGE_KEY = 'agentflow:runs'

function loadPersistedRuns(): Record<string, PipelineRun> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? (JSON.parse(raw) as Record<string, PipelineRun>) : {}
  } catch {
    return {}
  }
}

function persistRuns(runs: Record<string, PipelineRun>): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(runs))
  } catch {
    // quota exceeded or private-browsing — ignore
  }
}

// ---------------------------------------------------------------------------

const PipelineContext = createContext<{
  state: PipelineState
  dispatch: React.Dispatch<PipelineAction>
}>({ state: initialState, dispatch: () => {} })

export function PipelineProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(pipelineReducer, {
    ...initialState,
    runs: loadPersistedRuns(),
  })

  // Keep a ref of current run IDs so the socket "connect" handler (set up
  // once) can always see the latest list without stale closures.
  const runIdsRef = useRef<string[]>([])
  useEffect(() => {
    runIdsRef.current = Object.keys(state.runs)
  }, [state.runs])

  // Persist runs to localStorage whenever they change.
  useEffect(() => {
    persistRuns(state.runs)
  }, [state.runs])

  useEffect(() => {
    const socket = connectSocket()

    // Remove any stale listeners from a previous mount before re-registering.
    // The socket is a module-level singleton so listeners accumulate across
    // hot-reloads / StrictMode double-invocations without this guard.
    socket.off('connect')
    socket.off('reconnecting')
    socket.off('disconnect')
    socket.off('pipeline:start')
    socket.off('pipeline:complete')
    socket.off('agent:start')
    socket.off('agent:complete')
    socket.off('agent:error')
    socket.off('agent:thinking')
    socket.off('pipeline:state')

    socket.on('connect', async () => {
      dispatch({ type: 'CONNECTION_CHANGE', payload: 'connected' })

      // Sync runs from server on connect to remove stale localStorage data
      try {
        const { data } = await apiClient.get<{ runs: any[] }>('/api/runs')
        const serverRuns = data.runs.map((r: any) => r.pipeline_state)
        dispatch({ type: 'SYNC_SERVER_RUNS', payload: serverRuns })

        // Join all server runs to receive real-time updates
        data.runs.forEach((r: any) => {
          socket.emit('join_run', { run_id: r.run_id })
        })
      } catch (err) {
        console.error('Failed to sync runs from server:', err)
      }
    })
    socket.on('reconnecting', () =>
      dispatch({ type: 'CONNECTION_CHANGE', payload: 'reconnecting' })
    )
    socket.on('disconnect', () => dispatch({ type: 'CONNECTION_CHANGE', payload: 'disconnected' }))

    socket.on('pipeline:start', (data: PipelineStartEvent) => {
      // Auto-join the run's room to receive subsequent agent events
      socket.emit('join_run', { run_id: data.run_id })
      dispatch({ type: 'PIPELINE_START', payload: data })
    })
    socket.on('pipeline:complete', (data: PipelineCompleteEvent) =>
      dispatch({ type: 'PIPELINE_COMPLETE', payload: data })
    )
    socket.on('agent:start', (data: AgentStartEvent) =>
      dispatch({ type: 'AGENT_START', payload: data })
    )
    socket.on('agent:complete', (data: AgentCompleteEvent) =>
      dispatch({ type: 'AGENT_COMPLETE', payload: data })
    )
    socket.on('agent:error', (data: AgentErrorEvent) =>
      dispatch({ type: 'AGENT_ERROR', payload: data })
    )
    socket.on('agent:thinking', (data: AgentThinkingEvent) =>
      dispatch({ type: 'AGENT_THINKING', payload: data })
    )
    socket.on('pipeline:state', (data: PipelineStateSnapshot) =>
      dispatch({ type: 'RESTORE_RUN', payload: data })
    )

    return () => {
      socket.off('connect')
      socket.off('reconnecting')
      socket.off('disconnect')
      socket.off('pipeline:start')
      socket.off('pipeline:complete')
      socket.off('agent:start')
      socket.off('agent:complete')
      socket.off('agent:error')
      socket.off('agent:thinking')
      socket.off('pipeline:state')
      disconnectSocket()
    }
  }, [])

  return <PipelineContext.Provider value={{ state, dispatch }}>{children}</PipelineContext.Provider>
}

export function usePipelineContext() {
  const ctx = useContext(PipelineContext)
  if (!ctx) {
    throw new Error('usePipelineContext must be used within PipelineProvider')
  }
  return ctx
}

export function useActiveRun(): PipelineRun | null {
  const { state } = usePipelineContext()
  if (!state.activeRunId) return null
  return state.runs[state.activeRunId] ?? null
}

export function useRuns(): PipelineRun[] {
  const { state } = usePipelineContext()
  return Object.values(state.runs).sort(
    (a, b) => new Date(b.startTime).getTime() - new Date(a.startTime).getTime()
  )
}

export function useDeleteRun() {
  const { dispatch } = usePipelineContext()
  const deleteMutation = useDeleteRunMutation()

  return async (runId: string) => {
    try {
      await deleteMutation.mutateAsync(runId)
    } catch {
      // server-side delete failed — remove from UI anyway
    }
    dispatch({ type: 'DELETE_RUN', payload: runId })
  }
}

export { getSocket }
