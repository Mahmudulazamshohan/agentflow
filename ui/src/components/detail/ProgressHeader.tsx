import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { PipelineRun } from '@/types/events'
import { cn } from '@/lib/utils'
import { getAgentColor } from '@/lib/agent-colors'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogFooter,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog'
import { useStopRunMutation } from '@/hooks/use-api'
import { ArrowLeft, CheckCircle2, Circle, Clock, Loader2, Square, XCircle } from 'lucide-react'

interface ProgressHeaderProps {
  run: PipelineRun
}

export function ProgressHeader({ run }: ProgressHeaderProps) {
  const [confirmOpen, setConfirmOpen] = useState(false)
  const stopMutation = useStopRunMutation()
  const stopping = stopMutation.isPending

  const stages = run.pipeline_stages
  const completedCount = stages.filter((s) => run.agents[s]?.status === 'completed').length
  const activeStage = stages.find((s) => run.agents[s]?.status === 'active')
  const progress =
    run.status === 'queued'
      ? 0
      : run.status === 'completed'
        ? 100
        : run.status === 'failed'
          ? (completedCount / stages.length) * 100
          : ((completedCount + (activeStage ? 0.5 : 0)) / stages.length) * 100

  const confirmStop = async () => {
    setConfirmOpen(false)
    try {
      await stopMutation.mutateAsync(run.run_id)
    } catch {
      // ignored
    }
  }

  return (
    <>
      <div className="shrink-0 border-b border-border/30 bg-card/80 backdrop-blur-md px-4 py-4 relative z-30 md:px-6">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex min-w-0 items-center gap-3">
            <Link
              to="/"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border/40 bg-background/70 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              aria-label="Back to dashboard"
              title="Back to dashboard"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h2
                  className="truncate text-base font-bold text-foreground md:text-lg"
                  title={run.topic}
                >
                  {run.topic}
                </h2>
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="font-mono">{run.run_id}</span>
                <span className="text-border">/</span>
                <span className="truncate font-mono">{run.model_name || 'No model'}</span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 lg:justify-end">
            <span
              className={cn(
                'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-bold uppercase',
                run.status === 'queued' &&
                  'bg-sky-500/10 border-sky-500/20 text-sky-700 dark:text-sky-400',
                run.status === 'running' &&
                  'bg-blue-500/10 border-blue-500/20 text-blue-700 dark:text-blue-400',
                run.status === 'completed' &&
                  'bg-emerald-500/10 border-emerald-500/20 text-emerald-700 dark:text-emerald-400',
                run.status === 'failed' &&
                  'bg-rose-500/10 border-rose-500/20 text-rose-700 dark:text-rose-400',
                run.status === 'cancelled' &&
                  'bg-amber-500/10 border-amber-500/20 text-amber-700 dark:text-amber-400'
              )}
            >
              {run.status === 'queued' && <Clock className="h-3.5 w-3.5" />}
              {run.status === 'running' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {run.status === 'completed' && <CheckCircle2 className="h-3.5 w-3.5" />}
              {run.status === 'failed' && <XCircle className="h-3.5 w-3.5" />}
              {run.status === 'cancelled' && <Circle className="h-3.5 w-3.5" />}
              {run.status}
            </span>

            <div className="flex items-center gap-2 rounded-md border border-border/40 bg-background/60 px-2.5 py-1.5 text-xs text-muted-foreground">
              <span className="font-semibold text-foreground/80">{completedCount}</span>
              <span>/</span>
              <span>{stages.length} stages</span>
              {run.total_duration_ms != null && (
                <>
                  <span className="opacity-40">·</span>
                  <Clock className="h-3.5 w-3.5" />
                  <span>{(run.total_duration_ms / 1000).toFixed(1)}s</span>
                </>
              )}
            </div>

            {(run.status === 'queued' || run.status === 'running') && (
              <button
                onClick={() => setConfirmOpen(true)}
                disabled={stopping}
                className={cn(
                  'flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-all border cursor-pointer',
                  stopping
                    ? 'border-border text-muted-foreground cursor-not-allowed opacity-50 bg-muted/10'
                    : 'border-rose-500/25 bg-rose-500/5 dark:bg-red-500/5 text-rose-600 dark:text-red-400 hover:bg-rose-500/10 dark:hover:bg-red-500/15 hover:border-rose-500/50 active:scale-95 shadow-md shadow-rose-500/5'
                )}
              >
                {stopping ? (
                  <>
                    <div className="w-3 h-3 rounded-full border-2 border-current border-t-transparent animate-spin" />
                    <span>Stopping…</span>
                  </>
                ) : (
                  <>
                    <Square className="h-3.5 w-3.5 shrink-0 fill-current" />
                    <span>Stop</span>
                  </>
                )}
              </button>
            )}
          </div>
        </div>

        {/* Progress bar with glowing gradient */}
        <div className="relative h-1.5 rounded-full bg-muted/30 overflow-hidden border border-border/5 shadow-inner">
          <div
            className={cn(
              'absolute inset-y-0 left-0 rounded-full transition-all duration-700 ease-out',
              run.status === 'failed'
                ? 'bg-rose-500 shadow-[0_0_8px_rgba(239,68,68,0.5)]'
                : run.status === 'cancelled'
                  ? 'bg-amber-500 shadow-[0_0_8px_rgba(234,179,8,0.5)]'
                  : run.status === 'queued'
                    ? 'bg-sky-500 shadow-[0_0_8px_rgba(14,165,233,0.35)]'
                    : 'bg-gradient-to-r from-blue-500 via-emerald-500 to-cyan-500 shadow-[0_0_12px_rgba(16,185,129,0.25)]'
            )}
            style={{ width: `${progress}%` }}
          />
          {run.status === 'running' && (
            <div
              className="absolute inset-y-0 left-0 rounded-full bg-white/10 animate-pulse"
              style={{ width: `${progress}%` }}
            />
          )}
        </div>

        {/* Connected Process Flow Indicators */}
        <div className="flex flex-wrap items-center gap-y-2 mt-3.5 pt-2.5 border-t border-border/10">
          {stages.map((stage, i) => {
            const agent = run.agents[stage]
            const color = getAgentColor(i)
            const isAgentActive = agent?.status === 'active'
            const isAgentCompleted = agent?.status === 'completed'
            const isAgentError = agent?.status === 'error'

            return (
              <div key={stage} className="flex items-center gap-1.5 mr-2">
                <div
                  className={cn(
                    'h-2 w-2 rounded-full transition-all duration-500 relative flex items-center justify-center shrink-0',
                    isAgentActive && 'scale-110',
                    agent?.status === 'idle' && 'opacity-35 scale-75'
                  )}
                  style={{
                    backgroundColor: isAgentError ? 'rgb(239, 68, 68)' : color.base,
                    boxShadow: isAgentActive
                      ? `0 0 10px 1.5px ${color.base}`
                      : isAgentCompleted
                        ? `0 0 6px ${color.base}90`
                        : 'none',
                  }}
                >
                  {isAgentActive && (
                    <span
                      className="animate-ping absolute inline-flex h-full w-full rounded-full opacity-75"
                      style={{ backgroundColor: color.base }}
                    />
                  )}
                </div>

                <span
                  className={cn(
                    'text-[10px] font-bold uppercase transition-all duration-300',
                    isAgentActive
                      ? color.text
                      : isAgentCompleted
                        ? 'text-foreground/90 font-medium'
                        : isAgentError
                          ? 'text-rose-600 dark:text-red-400'
                          : 'text-muted-foreground/40'
                  )}
                >
                  {stage}
                </span>

                {i < stages.length - 1 && (
                  <span className="text-muted-foreground/20 text-[9px] font-bold font-mono ml-2">
                    →
                  </span>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Confirm stop dialog */}
      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent className="border border-border/40 bg-card/95 backdrop-blur-md rounded-xl max-w-sm">
          <DialogHeader>
            <div className="flex items-center gap-3 mb-2.5">
              <div className="w-9 h-9 rounded-xl bg-red-500/10 border border-red-500/20 flex items-center justify-center flex-shrink-0 shadow-inner">
                <Square className="h-4 w-4 text-red-400 fill-current" />
              </div>
              <DialogTitle className="text-base font-bold tracking-tight">
                Stop generation?
              </DialogTitle>
            </div>
            <DialogDescription className="text-xs text-muted-foreground/90 pl-12">
              <span className="block font-semibold text-foreground/80 mb-1 truncate">
                "{run.topic}"
              </span>
              This will cancel the active pipeline and release resources. Completed outputs will
              remain saved.
            </DialogDescription>
          </DialogHeader>

          <DialogFooter className="pt-3.5 flex sm:justify-end gap-2 border-t border-border/10 mt-1">
            <button
              onClick={() => setConfirmOpen(false)}
              className="rounded-lg px-3.5 py-2 text-xs font-semibold border border-border/40 hover:bg-muted/40 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={confirmStop}
              className="rounded-lg px-3.5 py-2 text-xs font-semibold bg-red-500 hover:bg-red-600 text-white transition-all active:scale-95"
            >
              Stop Run
            </button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
