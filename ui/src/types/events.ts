export interface PipelineStartEvent {
  run_id: string
  topic: string
  model_name: string
  pipeline_stages: string[]
  timestamp: string
}

export interface PipelineCompleteEvent {
  run_id: string
  output_path: string | null
  total_duration_ms: number
  timestamp: string
  status?: 'completed' | 'failed' | 'cancelled'
  error?: string
}

export interface AgentStartEvent {
  run_id: string
  agent_name: string
  model_name: string
  prompt_text: string
  tools: string[]
  timestamp: string
  thinking_enabled?: boolean
}

export interface AgentCompleteEvent {
  run_id: string
  agent_name: string
  output_summary: string
  duration_ms: number
  extra: Record<string, unknown>
  timestamp: string
}

export interface AgentErrorEvent {
  run_id: string
  agent_name: string
  error_message: string
  error_type: string
  timestamp: string
}

export interface AgentThinkingEvent {
  run_id: string
  agent_name: string
  content: string
  timestamp: string
}

export type PipelineEvent =
  | PipelineStartEvent
  | PipelineCompleteEvent
  | AgentStartEvent
  | AgentCompleteEvent
  | AgentErrorEvent
  | AgentThinkingEvent

export type AgentStatus = 'idle' | 'active' | 'completed' | 'error'
export type PipelineStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface AgentState {
  name: string
  status: AgentStatus
  startTime?: string
  duration_ms?: number
  prompt_text?: string
  output_summary?: string
  thinking: string[]
  error?: string
  model_name?: string
  tools?: string[]
  thinking_enabled?: boolean
}

export interface PipelineRun {
  run_id: string
  topic: string
  model_name: string
  status: PipelineStatus
  pipeline_stages: string[]
  agents: Record<string, AgentState>
  startTime: string
  total_duration_ms?: number
  output_path?: string | null
  error?: string
}

/** Server-side state snapshot emitted in response to join_run */
export interface PipelineStateSnapshot {
  run_id: string
  topic: string
  model_name: string
  status: string
  pipeline_stages: string[]
  timestamp?: string
  start_time?: string | null
  created_at?: string | null
  total_duration_ms?: number
  output_path?: string | null
  error?: string
  stages: Record<
    string,
    {
      event: string
      agent_name: string
      output_summary?: string
      duration_ms?: number
      error_message?: string
      error?: string
      model_name?: string
      tools?: string[]
      timestamp?: string
      start_time?: string | null
      status?: AgentStatus
      thinking?: string[]
      thinking_enabled?: boolean
    }
  >
}
