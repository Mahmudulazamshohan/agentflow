import { useRef, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Rocket, SearchX } from 'lucide-react'
import { useRuns } from '@/store/pipeline-context'
import { RunCard } from '@/components/dashboard/RunCard'
import { RunCardSkeleton } from '@/components/dashboard/RunCardSkeleton'
import { TimingChart } from '@/components/dashboard/TimingChart'
import { StatsCards } from '@/components/dashboard/StatsCards'
import { SearchFilter } from '@/components/dashboard/SearchFilter'
import { usePipelineContext } from '@/store/pipeline-context'
import { useRunFilter } from '@/hooks/useRunFilter'
import { EmptyState } from '@/components/ui/EmptyState'

export function DashboardPage() {
  const runs = useRuns()
  const { state } = usePipelineContext()
  const navigate = useNavigate()
  const prevCountRef = useRef(runs.length)
  const [highlightedRunId, setHighlightedRunId] = useState<string | null>(null)

  // All filter/sort/metadata logic extracted to a reusable hook
  const {
    filteredRuns,
    criteria,
    setCriteria,
    sort,
    setSort,
    availableModels,
    availableStages,
    availableTools,
  } = useRunFilter(runs)

  // Flash-highlight newly added runs
  useEffect(() => {
    if (runs.length > prevCountRef.current && runs.length > 0) {
      setHighlightedRunId(runs[0].run_id)
      const timer = setTimeout(() => {
        setHighlightedRunId(null)
      }, 2000)
      return () => clearTimeout(timer)
    }
    prevCountRef.current = runs.length
  }, [runs.length, runs])

  const latestCompleted = runs.find((r) => r.status === 'completed')

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page header */}
      <div className="flex flex-col gap-1.5">
        <h2 className="text-3xl font-extrabold tracking-tight text-gradient-indigo">Overview</h2>
        <p className="text-sm text-muted-foreground">
          Monitor and orchestrate your multi-agent LangGraph knowledge generation pipeline.
        </p>
      </div>

      <StatsCards runs={runs} />

      <div className="glass-card rounded-xl p-6 space-y-6">
        <SearchFilter
          criteria={criteria}
          onCriteriaChange={setCriteria}
          sort={sort}
          onSortChange={setSort}
          availableModels={availableModels}
          availableStages={availableStages}
          availableTools={availableTools}
        />

        {/* Skeleton while connecting */}
        {state.connectionStatus === 'disconnected' && runs.length === 0 ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            <RunCardSkeleton />
            <RunCardSkeleton />
            <RunCardSkeleton />
          </div>
        ) : filteredRuns.length === 0 ? (
          /* Empty states */
          runs.length === 0 ? (
            <EmptyState
              icon={Rocket}
              title="No pipeline runs yet"
              description='Click "New Run" or press ⌘N to start generating your first knowledge base.'
              variant="default"
            />
          ) : (
            <EmptyState
              icon={SearchX}
              title="No matching runs found"
              description="Try adjusting your search criteria or filter."
              variant="search"
            />
          )
        ) : (
          /* Run grid */
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {filteredRuns.map((run) => (
              <div
                key={run.run_id}
                className={
                  highlightedRunId === run.run_id
                    ? 'animate-in fade-in zoom-in-95 rounded-xl ring-2 ring-indigo-500/50 duration-500'
                    : ''
                }
              >
                <RunCard run={run} onClick={() => navigate(`/run/${run.run_id}`)} />
              </div>
            ))}
          </div>
        )}
      </div>

      {latestCompleted && (
        <div className="glass-card rounded-xl p-6">
          <TimingChart run={latestCompleted} />
        </div>
      )}
    </div>
  )
}
