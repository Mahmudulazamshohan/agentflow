import type { PipelineStatus } from './events'

export type ThinkingModeFilter = 'all' | 'thinking' | 'non-thinking'

export interface FilterCriteria {
  query: string
  status: PipelineStatus | 'all'
  modelName: string | 'all'
  thinkingMode: ThinkingModeFilter
  stages: string[]
  tools: string[]
}

export type SortField = 'startTime' | 'total_duration_ms'
export type SortOrder = 'asc' | 'desc'

export interface SortCriteria {
  field: SortField
  order: SortOrder
}
