import { describe, it, expect } from 'vitest'

// Inline the reducer for isolated unit testing
type ConnectionStatus = 'connected' | 'reconnecting' | 'disconnected'

interface AgentState {
  name: string
  status: 'idle' | 'active' | 'completed' | 'error'
  thinking: string[]
  prompt_text?: string
  output_summary?: string
  duration_ms?: number
  error?: string
  startTime?: string
}

interface PipelineRun {
  run_id: string
  topic: string
  model_name: string
  status: 'running' | 'completed' | 'failed'
  pipeline_stages: string[]
  agents: Record<string, AgentState>
  startTime: string
  total_duration_ms?: number
  output_path?: string
}

interface PipelineState {
  runs: Record<string, PipelineRun>
  activeRunId: string | null
  connectionStatus: ConnectionStatus
}

type PipelineAction =
  | {
      type: 'PIPELINE_START'
      payload: {
        run_id: string
        topic: string
        model_name: string
        pipeline_stages: string[]
        timestamp: string
      }
    }
  | {
      type: 'PIPELINE_COMPLETE'
      payload: { run_id: string; output_path: string; total_duration_ms: number; timestamp: string }
    }
  | {
      type: 'AGENT_START'
      payload: {
        run_id: string
        agent_name: string
        model_name: string
        prompt_text: string
        timestamp: string
      }
    }
  | {
      type: 'AGENT_COMPLETE'
      payload: {
        run_id: string
        agent_name: string
        output_summary: string
        duration_ms: number
        extra: Record<string, unknown>
        timestamp: string
      }
    }
  | {
      type: 'AGENT_ERROR'
      payload: {
        run_id: string
        agent_name: string
        error_message: string
        error_type: string
        timestamp: string
      }
    }
  | {
      type: 'AGENT_THINKING'
      payload: { run_id: string; agent_name: string; content: string; timestamp: string }
    }
  | { type: 'CONNECTION_CHANGE'; payload: ConnectionStatus }
  | { type: 'SET_ACTIVE_RUN'; payload: string | null }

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
      const { run_id, output_path, total_duration_ms } = action.payload
      const run = state.runs[run_id]
      if (!run) return state
      return {
        ...state,
        runs: {
          ...state.runs,
          [run_id]: { ...run, status: 'completed', output_path, total_duration_ms },
        },
      }
    }
    case 'AGENT_START': {
      const { run_id, agent_name, prompt_text, timestamp } = action.payload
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
              [agent_name]: { ...agent, thinking: [...agent.thinking, content] },
            },
          },
        },
      }
    }
    case 'CONNECTION_CHANGE':
      return { ...state, connectionStatus: action.payload }
    case 'SET_ACTIVE_RUN':
      return { ...state, activeRunId: action.payload }
    default:
      return state
  }
}

const initialState: PipelineState = {
  runs: {},
  activeRunId: null,
  connectionStatus: 'disconnected',
}

describe('pipelineReducer', () => {
  it('handles PIPELINE_START — creates run and sets activeRunId', () => {
    const action: PipelineAction = {
      type: 'PIPELINE_START',
      payload: {
        run_id: 'r1',
        topic: 'Rust',
        model_name: 'qwen3:27b',
        pipeline_stages: ['researcher', 'synthesizer', 'critic', 'writer'],
        timestamp: '2024-01-01T00:00:00Z',
      },
    }
    const next = pipelineReducer(initialState, action)
    expect(next.activeRunId).toBe('r1')
    expect(next.runs['r1'].status).toBe('running')
    expect(next.runs['r1'].pipeline_stages).toHaveLength(4)
    expect(next.runs['r1'].agents.researcher.status).toBe('idle')
  })

  it('handles PIPELINE_COMPLETE — marks run completed with duration', () => {
    const state: PipelineState = {
      ...initialState,
      runs: {
        r1: {
          run_id: 'r1',
          topic: 'T',
          model_name: 'm',
          status: 'running',
          pipeline_stages: [],
          agents: {},
          startTime: 'ts',
        },
      },
    }
    const next = pipelineReducer(state, {
      type: 'PIPELINE_COMPLETE',
      payload: { run_id: 'r1', output_path: '/kb/t.md', total_duration_ms: 5000, timestamp: 'ts2' },
    })
    expect(next.runs['r1'].status).toBe('completed')
    expect(next.runs['r1'].total_duration_ms).toBe(5000)
  })

  it('handles AGENT_START — sets agent to active', () => {
    const state: PipelineState = {
      ...initialState,
      runs: {
        r1: {
          run_id: 'r1',
          topic: 'T',
          model_name: 'm',
          status: 'running',
          pipeline_stages: ['researcher'],
          agents: { researcher: { name: 'researcher', status: 'idle', thinking: [] } },
          startTime: 'ts',
        },
      },
    }
    const next = pipelineReducer(state, {
      type: 'AGENT_START',
      payload: {
        run_id: 'r1',
        agent_name: 'researcher',
        model_name: 'm',
        prompt_text: 'hello',
        timestamp: 'ts2',
      },
    })
    expect(next.runs['r1'].agents.researcher.status).toBe('active')
    expect(next.runs['r1'].agents.researcher.prompt_text).toBe('hello')
  })

  it('handles AGENT_COMPLETE — sets agent to completed with output', () => {
    const state: PipelineState = {
      ...initialState,
      runs: {
        r1: {
          run_id: 'r1',
          topic: 'T',
          model_name: 'm',
          status: 'running',
          pipeline_stages: ['researcher'],
          agents: { researcher: { name: 'researcher', status: 'active', thinking: [] } },
          startTime: 'ts',
        },
      },
    }
    const next = pipelineReducer(state, {
      type: 'AGENT_COMPLETE',
      payload: {
        run_id: 'r1',
        agent_name: 'researcher',
        output_summary: 'done',
        duration_ms: 1234,
        extra: {},
        timestamp: 'ts2',
      },
    })
    expect(next.runs['r1'].agents.researcher.status).toBe('completed')
    expect(next.runs['r1'].agents.researcher.duration_ms).toBe(1234)
  })

  it('handles AGENT_ERROR — sets agent and run to error/failed', () => {
    const state: PipelineState = {
      ...initialState,
      runs: {
        r1: {
          run_id: 'r1',
          topic: 'T',
          model_name: 'm',
          status: 'running',
          pipeline_stages: ['researcher'],
          agents: { researcher: { name: 'researcher', status: 'active', thinking: [] } },
          startTime: 'ts',
        },
      },
    }
    const next = pipelineReducer(state, {
      type: 'AGENT_ERROR',
      payload: {
        run_id: 'r1',
        agent_name: 'researcher',
        error_message: 'timeout',
        error_type: 'TimeoutError',
        timestamp: 'ts2',
      },
    })
    expect(next.runs['r1'].status).toBe('failed')
    expect(next.runs['r1'].agents.researcher.status).toBe('error')
    expect(next.runs['r1'].agents.researcher.error).toBe('timeout')
  })

  it('handles AGENT_THINKING — appends content to thinking array', () => {
    const state: PipelineState = {
      ...initialState,
      runs: {
        r1: {
          run_id: 'r1',
          topic: 'T',
          model_name: 'm',
          status: 'running',
          pipeline_stages: ['researcher'],
          agents: { researcher: { name: 'researcher', status: 'active', thinking: ['chunk1'] } },
          startTime: 'ts',
        },
      },
    }
    const next = pipelineReducer(state, {
      type: 'AGENT_THINKING',
      payload: { run_id: 'r1', agent_name: 'researcher', content: 'chunk2', timestamp: 'ts2' },
    })
    expect(next.runs['r1'].agents.researcher.thinking).toEqual(['chunk1', 'chunk2'])
  })

  it('handles CONNECTION_CHANGE', () => {
    const next = pipelineReducer(initialState, { type: 'CONNECTION_CHANGE', payload: 'connected' })
    expect(next.connectionStatus).toBe('connected')
  })

  it('handles SET_ACTIVE_RUN', () => {
    const next = pipelineReducer(initialState, { type: 'SET_ACTIVE_RUN', payload: 'r42' })
    expect(next.activeRunId).toBe('r42')
  })

  it('returns unchanged state for unknown run_id in AGENT_START', () => {
    const next = pipelineReducer(initialState, {
      type: 'AGENT_START',
      payload: {
        run_id: 'nope',
        agent_name: 'x',
        model_name: 'm',
        prompt_text: 'p',
        timestamp: 'ts',
      },
    })
    expect(next).toBe(initialState)
  })

  it('handles AGENT_START retry — resets downstream agents and clears metrics', () => {
    const state: PipelineState = {
      ...initialState,
      runs: {
        r1: {
          run_id: 'r1',
          topic: 'T',
          model_name: 'm',
          status: 'running',
          pipeline_stages: ['researcher', 'writer', 'critic'],
          agents: {
            researcher: {
              name: 'researcher',
              status: 'completed',
              duration_ms: 1000,
              thinking: [],
            },
            writer: {
              name: 'writer',
              status: 'completed',
              duration_ms: 2000,
              output_summary: 'draft',
              thinking: [],
            },
            critic: {
              name: 'critic',
              status: 'completed',
              duration_ms: 500,
              error: 'rejected',
              thinking: [],
            },
          },
          startTime: 'ts',
        },
      },
    }
    const next = pipelineReducer(state, {
      type: 'AGENT_START',
      payload: {
        run_id: 'r1',
        agent_name: 'writer',
        model_name: 'm',
        prompt_text: 'retry prompt',
        timestamp: 'ts2',
      },
    })

    // writer itself should be active and have cleared its old metrics
    expect(next.runs['r1'].agents.writer.status).toBe('active')
    expect(next.runs['r1'].agents.writer.prompt_text).toBe('retry prompt')
    expect(next.runs['r1'].agents.writer.output_summary).toBeUndefined()
    expect(next.runs['r1'].agents.writer.duration_ms).toBeUndefined()

    // researcher (upstream) should remain untouched
    expect(next.runs['r1'].agents.researcher.status).toBe('completed')
    expect(next.runs['r1'].agents.researcher.duration_ms).toBe(1000)

    // critic (downstream) should be reset to idle and cleared of metrics
    expect(next.runs['r1'].agents.critic.status).toBe('idle')
    expect(next.runs['r1'].agents.critic.error).toBeUndefined()
    expect(next.runs['r1'].agents.critic.duration_ms).toBeUndefined()
  })
})
