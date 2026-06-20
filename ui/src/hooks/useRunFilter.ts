import { useMemo, useState } from 'react'
import type { PipelineRun } from '@/types/events'
import type { FilterCriteria, SortCriteria } from '@/types/filter'

const DEFAULT_CRITERIA: FilterCriteria = {
  query: '',
  status: 'all',
  modelName: 'all',
  thinkingMode: 'all',
  stages: [],
  tools: [],
}

const DEFAULT_SORT: SortCriteria = {
  field: 'startTime',
  order: 'desc',
}

export interface UseRunFilterReturn {
  /** Filtered and sorted runs ready for rendering. */
  filteredRuns: PipelineRun[]
  /** Current filter criteria state. */
  criteria: FilterCriteria
  /** Update filter criteria (functional or direct). */
  setCriteria: React.Dispatch<React.SetStateAction<FilterCriteria>>
  /** Current sort criteria state. */
  sort: SortCriteria
  /** Update sort. */
  setSort: React.Dispatch<React.SetStateAction<SortCriteria>>
  /** Unique model names observed across all runs. */
  availableModels: string[]
  /** Unique agent stage names observed across all runs. */
  availableStages: string[]
  /** Unique tool names observed across all runs. */
  availableTools: string[]
  /** Number of non-default filter criteria currently active. */
  activeFilterCount: number
  /** Reset all filters and sort to defaults. */
  clearFilters: () => void
}

/**
 * useRunFilter
 *
 * Encapsulates all filter, sort, and metadata-extraction logic that was
 * previously inline in DashboardPage. Makes that component purely presentational
 * and makes the filter logic independently testable.
 *
 * @example
 * const { filteredRuns, criteria, setCriteria, sort, setSort, availableModels } = useRunFilter(runs)
 */
export function useRunFilter(runs: PipelineRun[]): UseRunFilterReturn {
  const [criteria, setCriteria] = useState<FilterCriteria>(DEFAULT_CRITERIA)
  const [sort, setSort] = useState<SortCriteria>(DEFAULT_SORT)

  const availableModels = useMemo(() => {
    const models = new Set<string>()
    runs.forEach((run) => {
      if (run.model_name) models.add(run.model_name)
      Object.values(run.agents).forEach((agent) => {
        if (agent.model_name) models.add(agent.model_name)
      })
    })
    return Array.from(models).sort()
  }, [runs])

  const availableStages = useMemo(() => {
    const stages = new Set<string>()
    runs.forEach((run) => {
      Object.keys(run.agents).forEach((agentName) => stages.add(agentName))
    })
    return Array.from(stages).sort()
  }, [runs])

  const availableTools = useMemo(() => {
    const tools = new Set<string>()
    runs.forEach((run) => {
      Object.values(run.agents).forEach((agent) => {
        agent.tools?.forEach((tool) => tools.add(tool))
      })
    })
    return Array.from(tools).sort()
  }, [runs])

  const filteredRuns = useMemo(() => {
    const filtered = runs.filter((run) => {
      // 1. Status filter
      if (criteria.status !== 'all' && run.status !== criteria.status) return false

      // 2. Text query filter (topic search)
      if (criteria.query && !run.topic.toLowerCase().includes(criteria.query.toLowerCase()))
        return false

      // 3. Model name filter
      if (criteria.modelName !== 'all') {
        const matchesRunModel = run.model_name === criteria.modelName
        const matchesAgentModel = Object.values(run.agents).some(
          (agent) => agent.model_name === criteria.modelName
        )
        if (!matchesRunModel && !matchesAgentModel) return false
      }

      // 4. Thinking mode filter
      if (criteria.thinkingMode !== 'all') {
        const hasThinkingAgent = Object.values(run.agents).some((a) => a.thinking_enabled === true)
        if (criteria.thinkingMode === 'thinking' && !hasThinkingAgent) return false
        if (criteria.thinkingMode === 'non-thinking' && hasThinkingAgent) return false
      }

      // 5. Agent stage filter (any match)
      if (criteria.stages.length > 0) {
        if (!Object.keys(run.agents).some((s) => criteria.stages.includes(s))) return false
      }

      // 6. Tools filter (any match)
      if (criteria.tools.length > 0) {
        const hasTool = Object.values(run.agents).some((agent) =>
          agent.tools?.some((t) => criteria.tools.includes(t))
        )
        if (!hasTool) return false
      }

      return true
    })

    // Sort with deterministic run_id tiebreaker
    return [...filtered].sort((a, b) => {
      if (sort.field === 'total_duration_ms') {
        const valA = a.total_duration_ms
        const valB = b.total_duration_ms
        if (valA === undefined && valB === undefined) return a.run_id.localeCompare(b.run_id)
        if (valA === undefined) return 1
        if (valB === undefined) return -1
        if (valA === valB) return a.run_id.localeCompare(b.run_id)
        return sort.order === 'asc' ? valA - valB : valB - valA
      }
      const valA = a.startTime
      const valB = b.startTime
      if (valA === valB) return a.run_id.localeCompare(b.run_id)
      return sort.order === 'asc' ? valA.localeCompare(valB) : valB.localeCompare(valA)
    })
  }, [runs, criteria, sort])

  const activeFilterCount = useMemo(
    () =>
      (criteria.modelName !== 'all' ? 1 : 0) +
      (criteria.thinkingMode !== 'all' ? 1 : 0) +
      criteria.stages.length +
      criteria.tools.length,
    [criteria]
  )

  const clearFilters = () => {
    setCriteria(DEFAULT_CRITERIA)
    setSort(DEFAULT_SORT)
  }

  return {
    filteredRuns,
    criteria,
    setCriteria,
    sort,
    setSort,
    availableModels,
    availableStages,
    availableTools,
    activeFilterCount,
    clearFilters,
  }
}
