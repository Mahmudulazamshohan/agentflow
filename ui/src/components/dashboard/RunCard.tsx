import { Cpu, Clock, Calendar, Trash2, Loader2 } from 'lucide-react'
import type { PipelineRun } from '@/types/events'
import { cn } from '@/lib/utils'
import { timeAgo } from '@/lib/time-ago'
import { useDeleteRun } from '@/store/pipeline-context'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { MetaChip } from '@/components/ui/MetaChip'
import { Tooltip } from '@/components/ui/Tooltip'
import { useConfirmAction } from '@/hooks/useConfirmAction'

interface RunCardProps {
  run: PipelineRun
  onClick: () => void
}

export function RunCard({ run, onClick }: RunCardProps) {
  const activeAgent = Object.values(run.agents).find((a) => a.status === 'active')
  const deleteRun = useDeleteRun()

  const { confirming, confirm, cancel } = useConfirmAction(() => deleteRun(run.run_id))

  return (
    <div className="group relative glass-card glass-card-hover rounded-xl overflow-hidden">
      <button onClick={onClick} className="w-full p-5 text-left cursor-pointer">
        {/* Header row: topic + status */}
        <div className="flex items-start justify-between gap-3 pr-6">
          <h3 className="font-semibold text-base text-foreground group-hover:text-indigo-300 transition-colors line-clamp-1">
            {run.topic}
          </h3>
          <StatusBadge status={run.status} size="sm" />
        </div>

        {/* Metadata row */}
        <div className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1">
          <MetaChip icon={Cpu} label={run.model_name} truncateAt="120px" />
          <span className="text-muted-foreground/40 text-xs">·</span>
          <MetaChip icon={Calendar} label={timeAgo(run.startTime)} />
          {run.total_duration_ms && (
            <>
              <span className="text-muted-foreground/40 text-xs">·</span>
              <MetaChip icon={Clock} label={`${(run.total_duration_ms / 1000).toFixed(1)}s`} />
            </>
          )}
        </div>

        {/* Queued indicator */}
        {run.status === 'queued' && (
          <div className="mt-4 flex items-center gap-2 rounded-lg bg-sky-500/5 border border-sky-500/10 px-3 py-1.5 text-xs text-sky-300 font-semibold w-fit">
            <Clock className="w-3.5 h-3.5 text-sky-400" />
            <span>Waiting in queue...</span>
          </div>
        )}

        {/* Active agent indicator */}
        {activeAgent && (
          <div className="mt-4 flex items-center gap-2 rounded-lg bg-indigo-500/5 border border-indigo-500/10 px-3 py-1.5 text-xs text-indigo-300 font-semibold w-fit">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-400" />
            <span className="capitalize">{activeAgent.name} agent working...</span>
          </div>
        )}
      </button>

      {/* Delete button — appears on hover */}
      <div
        className={cn(
          'absolute top-4 right-4 flex items-center gap-1 transition-all duration-200',
          confirming ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'
        )}
      >
        {confirming ? (
          <div className="flex items-center gap-1 bg-card border border-border/60 rounded-lg p-1 shadow-lg shadow-black/40">
            <button
              onClick={confirm}
              className="rounded px-2.5 py-1 text-[10px] font-bold bg-rose-600 hover:bg-rose-500 text-white transition-colors cursor-pointer"
            >
              Confirm
            </button>
            <button
              onClick={cancel}
              className="rounded px-2.5 py-1 text-[10px] font-bold bg-muted hover:bg-muted/80 text-muted-foreground transition-colors cursor-pointer"
            >
              Cancel
            </button>
          </div>
        ) : (
          <Tooltip content="Delete run" placement="left">
            <button
              onClick={confirm}
              className="rounded-lg p-1.5 text-muted-foreground hover:text-rose-400 hover:bg-rose-500/10 border border-transparent hover:border-rose-500/20 bg-card/60 backdrop-blur-sm transition-all duration-200 cursor-pointer shadow-sm"
              aria-label="Delete run"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </Tooltip>
        )}
      </div>
    </div>
  )
}
