import { useParams, useNavigate } from 'react-router-dom'
import { usePipelineContext } from '@/store/pipeline-context'
import { AgentFlowGraph } from '@/components/flow/AgentFlowGraph'
import { DetailPanel } from '@/components/detail/DetailPanel'
import { ProgressHeader } from '@/components/detail/ProgressHeader'
import { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import { getSocket } from '@/lib/socket'
import { cn } from '@/lib/utils'
import { StatusBadge } from '@/components/ui/StatusBadge'
import type { StatusToken } from '@/components/ui/StatusBadge'
import { LoadingSpinner } from '@/components/ui/LoadingSpinner'
import { MetaChip } from '@/components/ui/MetaChip'
import {
  AlertTriangle,
  Clock,
  FileText,
  MousePointer2,
  Network,
  PanelRightOpen,
  RefreshCw,
  Timer,
} from 'lucide-react'
import { useGenerateRunMutation } from '@/hooks/use-api'

function formatDuration(ms?: number | null): string {
  if (ms == null) return 'Pending'
  const seconds = Math.max(0, Math.round(ms / 1000))
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  const remaining = seconds % 60
  if (minutes < 60) return `${minutes}m ${remaining}s`
  const hours = Math.floor(minutes / 60)
  return `${hours}h ${minutes % 60}m`
}

/** Maps any run/agent status string to a StatusToken for StatusBadge */
function toStatusToken(status: string): StatusToken {
  const known = ['queued', 'running', 'completed', 'failed', 'cancelled', 'active', 'error', 'idle']
  return (known.includes(status) ? status : 'idle') as StatusToken
}

export function FlowGraphPage() {
  const { runId } = useParams<{ runId: string }>()
  const { state } = usePipelineContext()
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null)
  const [sidebarWidth, setSidebarWidth] = useState(420)
  const isResizing = useRef(false)

  const navigate = useNavigate()
  const generateMutation = useGenerateRunMutation()
  const [rerunError, setRerunError] = useState<string | null>(null)

  const handleRerun = async () => {
    if (!run) return
    setRerunError(null)
    try {
      const data = await generateMutation.mutateAsync({
        topic: run.topic,
        model: run.model_name || undefined,
        force: true,
      })
      navigate(`/run/${data.run_id}`)
    } catch (err) {
      setRerunError(err instanceof Error ? err.message : 'Failed to rerun')
    }
  }

  const run = runId ? state.runs[runId] : null
  const stages = useMemo(() => run?.pipeline_stages ?? [], [run?.pipeline_stages])
  const completedCount = useMemo(
    () => stages.filter((stage) => run?.agents[stage]?.status === 'completed').length,
    [run?.agents, stages]
  )

  useEffect(() => {
    if (!runId) return
    const socket = getSocket()
    if (socket) {
      socket.emit('join_run', { run_id: runId })
    }
  }, [runId])

  const startResize = useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    isResizing.current = true
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'

    const onMove = (ev: MouseEvent) => {
      if (!isResizing.current) return
      const newWidth = window.innerWidth - ev.clientX
      setSidebarWidth(Math.max(320, Math.min(700, newWidth)))
    }
    const onUp = () => {
      isResizing.current = false
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
    }
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
  }, [])

  if (!run) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <LoadingSpinner size="lg" label="Loading run" />
          <span className="text-sm text-muted-foreground">Loading run…</span>
        </div>
      </div>
    )
  }

  const startedAt = run.startTime ? new Date(run.startTime) : null

  return (
    <div className="flex h-full flex-col bg-background">
      <ProgressHeader run={run} />

      <div className="grid flex-1 min-h-0 grid-cols-1 lg:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="border-b border-border/30 bg-background/80 p-4 lg:border-b-0 lg:border-r lg:overflow-auto">
          <div className="space-y-4">
            <div className="space-y-3">
              {/* Run status badge — uses canonical StatusBadge */}
              <StatusBadge status={toStatusToken(run.status)} size="md" />

              <div className="grid grid-cols-2 gap-2">
                <div className="rounded-lg border border-border/40 bg-card/60 p-3">
                  <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                    <Network className="h-3.5 w-3.5" />
                    Stages
                  </div>
                  <div className="mt-1 text-lg font-bold tabular-nums">
                    {completedCount}/{stages.length}
                  </div>
                </div>
                <div className="rounded-lg border border-border/40 bg-card/60 p-3">
                  <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                    <Timer className="h-3.5 w-3.5" />
                    Duration
                  </div>
                  <div className="mt-1 text-lg font-bold tabular-nums">
                    {formatDuration(run.total_duration_ms)}
                  </div>
                </div>
              </div>

              <div className="rounded-lg border border-border/40 bg-card/60 p-3 text-xs text-muted-foreground">
                <div className="flex items-center gap-2 font-semibold text-foreground text-sm">
                  <Clock className="h-3.5 w-3.5 text-muted-foreground" />
                  {startedAt ? startedAt.toLocaleString() : 'Start time unavailable'}
                </div>
                <MetaChip
                  icon={undefined}
                  label={run.model_name || 'No model recorded'}
                  className="mt-2 font-mono text-[11px] text-muted-foreground"
                  truncateAt="220px"
                />
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
                  Pipeline
                </h3>
                <span className="text-[11px] text-muted-foreground">Select a stage</span>
              </div>

              <div className="space-y-1.5">
                {stages.map((stage, index) => {
                  const agent = run.agents[stage]
                  const agentStatusToken = toStatusToken(agent?.status ?? 'idle')
                  const isSelected = selectedAgent === stage

                  return (
                    <button
                      key={stage}
                      type="button"
                      onClick={() => setSelectedAgent(stage)}
                      className={cn(
                        'flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors',
                        isSelected
                          ? 'border-primary/40 bg-primary/10 text-foreground'
                          : 'border-border/30 bg-card/40 hover:bg-card'
                      )}
                    >
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-border/40 bg-background text-[11px] font-bold tabular-nums">
                        {index + 1}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-semibold capitalize">
                          {stage}
                        </span>
                        <span className="block truncate text-[11px] text-muted-foreground">
                          {agent?.tools?.length ? `${agent.tools.length} tools` : 'No tools'} ·{' '}
                          {formatDuration(agent?.duration_ms)}
                        </span>
                      </span>
                      <StatusBadge
                        status={agentStatusToken}
                        size="xs"
                        noAnimation={agentStatusToken !== 'active'}
                      />
                    </button>
                  )
                })}
              </div>
            </div>

            {run.output_path && (
              <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                  <FileText className="h-4 w-4" />
                  Output saved
                </div>
                <p className="mt-1 break-all font-mono text-[11px] text-muted-foreground">
                  {run.output_path}
                </p>
              </div>
            )}

            {run.error && (
              <div className="rounded-lg border border-rose-500/20 bg-rose-500/5 p-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-rose-700 dark:text-rose-400">
                  <AlertTriangle className="h-4 w-4" />
                  Run error
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{run.error}</p>
              </div>
            )}

            {['failed', 'cancelled', 'completed'].includes(run.status) && (
              <div className="space-y-2">
                <button
                  type="button"
                  onClick={handleRerun}
                  disabled={generateMutation.isPending}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-border/40 bg-card/60 px-3 py-2.5 text-sm font-semibold text-foreground transition-colors hover:bg-card disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <RefreshCw className={cn('h-3.5 w-3.5', generateMutation.isPending && 'animate-spin')} />
                  {generateMutation.isPending ? 'Starting…' : 'Rerun'}
                </button>
                {rerunError && (
                  <p className="text-xs text-rose-600 dark:text-rose-400">{rerunError}</p>
                )}
              </div>
            )}
          </div>
        </aside>

        <div className="flex min-h-0 min-w-0 flex-col">
          <div className="flex items-center justify-between border-b border-border/20 bg-card/30 px-4 py-2.5 text-xs text-muted-foreground">
            <div className="flex items-center gap-2">
              <MousePointer2 className="h-3.5 w-3.5" />
              Click a stage to inspect prompts, streaming output, tools, and errors.
            </div>
            {selectedAgent && (
              <button
                type="button"
                onClick={() => setSelectedAgent(null)}
                className="hidden items-center gap-1.5 rounded-md border border-border/40 px-2 py-1 font-semibold text-foreground transition-colors hover:bg-muted lg:inline-flex"
              >
                <PanelRightOpen className="h-3.5 w-3.5" />
                Hide detail
              </button>
            )}
          </div>

          <div className="flex flex-1 min-h-0">
            <div className={cn('flex-1 min-w-0', selectedAgent && 'max-lg:hidden')}>
              <AgentFlowGraph
                run={run}
                selectedAgent={selectedAgent}
                onSelectAgent={setSelectedAgent}
              />
            </div>
            {selectedAgent && (
              <>
                <div
                  className="hidden w-1 cursor-col-resize hover:bg-primary/30 active:bg-primary/50 transition-colors flex-shrink-0 lg:flex"
                  onMouseDown={startResize}
                  role="separator"
                  aria-orientation="vertical"
                  aria-label="Resize detail panel"
                >
                  <div className="h-full w-full flex items-center justify-center">
                    <div className="w-0.5 h-8 rounded-full bg-border" />
                  </div>
                </div>
                <DetailPanel
                  run={run}
                  agentName={selectedAgent}
                  onClose={() => setSelectedAgent(null)}
                  width={sidebarWidth}
                />
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
