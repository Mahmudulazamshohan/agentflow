import { useState } from 'react'
import {
  Search,
  SlidersHorizontal,
  Cpu,
  Clock,
  Sparkles,
  Wrench,
  ChevronDown,
  ChevronUp,
  Check,
} from 'lucide-react'
import type { FilterCriteria, SortCriteria, ThinkingModeFilter } from '@/types/filter'
import type { PipelineStatus } from '@/types/events'

interface SearchFilterProps {
  criteria: FilterCriteria
  onCriteriaChange: (updater: (prev: FilterCriteria) => FilterCriteria) => void
  sort: SortCriteria
  onSortChange: (sort: SortCriteria) => void
  availableModels: string[]
  availableStages: string[]
  availableTools: string[]
}

const statusOptions: { value: PipelineStatus | 'all'; label: string }[] = [
  { value: 'all', label: 'All Status' },
  { value: 'queued', label: 'Queued' },
  { value: 'running', label: 'Running' },
  { value: 'completed', label: 'Completed' },
  { value: 'failed', label: 'Failed' },
]

export function SearchFilter({
  criteria,
  onCriteriaChange,
  sort,
  onSortChange,
  availableModels,
  availableStages,
  availableTools,
}: SearchFilterProps) {
  const [showAdvanced, setShowAdvanced] = useState(false)

  const toggleStage = (stage: string) => {
    onCriteriaChange((prev) => {
      const isSelected = prev.stages.includes(stage)
      const nextStages = isSelected
        ? prev.stages.filter((s) => s !== stage)
        : [...prev.stages, stage]
      return { ...prev, stages: nextStages }
    })
  }

  const toggleTool = (tool: string) => {
    onCriteriaChange((prev) => {
      const isSelected = prev.tools.includes(tool)
      const nextTools = isSelected ? prev.tools.filter((t) => t !== tool) : [...prev.tools, tool]
      return { ...prev, tools: nextTools }
    })
  }

  const clearFilters = () => {
    onCriteriaChange(() => ({
      query: '',
      status: 'all',
      modelName: 'all',
      thinkingMode: 'all',
      stages: [],
      tools: [],
    }))
  }

  const activeFilterCount =
    (criteria.modelName !== 'all' ? 1 : 0) +
    (criteria.thinkingMode !== 'all' ? 1 : 0) +
    criteria.stages.length +
    criteria.tools.length

  return (
    <div className="space-y-4">
      {/* Top Search and Sort controls */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground/85" />
          <input
            type="text"
            placeholder="Search topic or keywords..."
            value={criteria.query}
            onChange={(e) => onCriteriaChange((prev) => ({ ...prev, query: e.target.value }))}
            className="w-full rounded-lg border border-border/40 bg-muted/20 pl-10 pr-4 py-2.5 text-sm placeholder:text-muted-foreground/60 focus:outline-none focus:border-indigo-500/50 focus:ring-4 focus:ring-indigo-500/10 transition-all duration-200"
          />
        </div>

        <div className="flex items-center gap-2">
          {/* Status selector */}
          <div className="flex gap-0.5 rounded-lg border border-border/40 bg-muted/10 p-1 overflow-x-auto max-w-full">
            {statusOptions.map((s) => (
              <button
                key={s.value}
                type="button"
                onClick={() => onCriteriaChange((prev) => ({ ...prev, status: s.value }))}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold tracking-wide transition-all duration-200 cursor-pointer shrink-0 ${
                  criteria.status === s.value
                    ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/15'
                    : 'text-muted-foreground hover:text-foreground hover:bg-muted/40'
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>

          {/* Sort selection */}
          <select
            value={`${sort.field}-${sort.order}`}
            onChange={(e) => {
              const [field, order] = e.target.value.split('-')
              onSortChange({ field: field as any, order: order as any })
            }}
            className="rounded-lg border border-border/40 bg-muted/20 px-3 py-2 text-xs font-semibold text-foreground focus:outline-none focus:border-indigo-500/50 cursor-pointer h-full"
          >
            <option value="startTime-desc">Newest First</option>
            <option value="startTime-asc">Oldest First</option>
            <option value="total_duration_ms-asc">Fastest First</option>
            <option value="total_duration_ms-desc">Slowest First</option>
          </select>

          {/* Advanced Toggle */}
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className={`flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition-all duration-200 cursor-pointer h-full ${
              showAdvanced || activeFilterCount > 0
                ? 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400'
                : 'border-border/40 hover:bg-muted/30 text-muted-foreground hover:text-foreground'
            }`}
          >
            <SlidersHorizontal className="w-3.5 h-3.5" />
            <span>Filters</span>
            {activeFilterCount > 0 && (
              <span className="ml-1 flex h-4 w-4 items-center justify-center rounded-full bg-indigo-600 text-[9px] font-bold text-white">
                {activeFilterCount}
              </span>
            )}
            {showAdvanced ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        </div>
      </div>

      {/* Collapsible Advanced Filters Panel */}
      {showAdvanced && (
        <div className="glass-card rounded-xl p-5 border border-indigo-500/10 grid gap-5 md:grid-cols-2 lg:grid-cols-4 animate-in fade-in slide-in-from-top-4 duration-300">
          {/* 1. LLM Model */}
          <div className="space-y-2">
            <label className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1">
              <Cpu className="w-3.5 h-3.5 text-blue-400" />
              <span>LLM Model</span>
            </label>
            <select
              value={criteria.modelName}
              onChange={(e) => onCriteriaChange((prev) => ({ ...prev, modelName: e.target.value }))}
              className="w-full rounded-lg border border-border/40 bg-muted/20 p-2.5 text-xs font-semibold text-foreground focus:outline-none focus:border-indigo-500/50 cursor-pointer"
            >
              <option value="all">All Models</option>
              {availableModels.map((model) => (
                <option key={model} value={model}>
                  {model}
                </option>
              ))}
            </select>
          </div>

          {/* 2. Thinking Mode */}
          <div className="space-y-2">
            <label className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1">
              <Sparkles className="w-3.5 h-3.5 text-purple-400" />
              <span>Thinking Mode</span>
            </label>
            <div className="flex gap-1 rounded-lg border border-border/40 bg-muted/10 p-1">
              {(['all', 'thinking', 'non-thinking'] as ThinkingModeFilter[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => onCriteriaChange((prev) => ({ ...prev, thinkingMode: mode }))}
                  className={`flex-1 rounded-md py-1.5 text-[10px] font-bold uppercase tracking-wider transition-all cursor-pointer ${
                    criteria.thinkingMode === mode
                      ? 'bg-indigo-500/25 border border-indigo-500/30 text-indigo-300'
                      : 'border border-transparent text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {mode.replace('-', ' ')}
                </button>
              ))}
            </div>
          </div>

          {/* 3. Pipeline Stages */}
          <div className="space-y-2">
            <label className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1">
              <Clock className="w-3.5 h-3.5 text-emerald-400" />
              <span>Agent Stages</span>
            </label>
            <div className="flex flex-wrap gap-1.5">
              {availableStages.map((stage) => {
                const isSelected = criteria.stages.includes(stage)
                return (
                  <button
                    key={stage}
                    type="button"
                    onClick={() => toggleStage(stage)}
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[10px] font-bold capitalize tracking-wide border transition-all cursor-pointer ${
                      isSelected
                        ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                        : 'bg-muted/20 border-border/40 text-muted-foreground hover:text-foreground'
                    }`}
                  >
                    {isSelected && <Check className="w-2.5 h-2.5" />}
                    <span>{stage}</span>
                  </button>
                )
              })}
              {availableStages.length === 0 && (
                <span className="text-xs text-muted-foreground/60 italic">No stages detected</span>
              )}
            </div>
          </div>

          {/* 4. Tools Used */}
          <div className="space-y-2">
            <label className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1">
              <Wrench className="w-3.5 h-3.5 text-amber-400" />
              <span>Agent Tools</span>
            </label>
            <div className="flex flex-wrap gap-1.5">
              {availableTools.map((tool) => {
                const isSelected = criteria.tools.includes(tool)
                return (
                  <button
                    key={tool}
                    type="button"
                    onClick={() => toggleTool(tool)}
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[10px] font-bold tracking-wide border transition-all cursor-pointer ${
                      isSelected
                        ? 'bg-amber-500/10 border-amber-500/30 text-amber-400'
                        : 'bg-muted/20 border-border/40 text-muted-foreground hover:text-foreground'
                    }`}
                  >
                    {isSelected && <Check className="w-2.5 h-2.5" />}
                    <span>{tool}</span>
                  </button>
                )
              })}
              {availableTools.length === 0 && (
                <span className="text-xs text-muted-foreground/60 italic">No tools detected</span>
              )}
            </div>
          </div>

          {/* Bottom Action Footer */}
          {activeFilterCount > 0 && (
            <div className="col-span-full flex justify-end border-t border-border/20 pt-3 mt-1">
              <button
                type="button"
                onClick={clearFilters}
                className="text-xs font-bold text-rose-400 hover:text-rose-300 transition-colors cursor-pointer"
              >
                Clear all filters
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
