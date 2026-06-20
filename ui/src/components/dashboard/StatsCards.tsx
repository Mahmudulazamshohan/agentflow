import { Activity, CheckCircle, Clock, ListChecks, Loader, XCircle } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { PipelineRun } from '@/types/events'
import { AnimatedCounter } from '@/components/ui/AnimatedCounter'
import { Tooltip } from '@/components/ui/Tooltip'
import { cn } from '@/lib/utils'

interface StatsCardsProps {
  runs: PipelineRun[]
}

interface StatItem {
  label: string
  tooltip: string
  rawValue: number
  displaySuffix?: string
  displayDecimals?: number
  icon: LucideIcon
  iconBg: string
  iconColor: string
  animate?: string
  accentGlow: string
}

export function StatsCards({ runs }: StatsCardsProps) {
  const total = runs.length
  const completed = runs.filter((r) => r.status === 'completed').length
  const failed = runs.filter((r) => r.status === 'failed').length
  const queued = runs.filter((r) => r.status === 'queued').length
  const running = runs.filter((r) => r.status === 'running').length
  const successRate = total > 0 ? Math.round((completed / total) * 100) : 0
  const avgDurationMs =
    completed > 0
      ? runs
          .filter((r) => r.status === 'completed' && r.total_duration_ms)
          .reduce((sum, r) => sum + (r.total_duration_ms ?? 0), 0) / completed
      : 0

  const stats: StatItem[] = [
    {
      label: 'Total Runs',
      tooltip: 'Total number of pipeline runs across all statuses',
      rawValue: total,
      icon: Activity,
      iconBg: 'bg-blue-500/10 border-blue-500/20',
      iconColor: 'text-blue-400',
      accentGlow: 'bg-blue-500/20',
    },
    {
      label: 'Success Rate',
      tooltip: `${completed} completed out of ${total} total runs`,
      rawValue: successRate,
      displaySuffix: '%',
      icon: CheckCircle,
      iconBg: 'bg-emerald-500/10 border-emerald-500/20',
      iconColor: 'text-emerald-400',
      accentGlow: 'bg-emerald-500/20',
    },
    {
      label: 'Avg Duration',
      tooltip: `Average completion time across ${completed} finished runs`,
      rawValue: avgDurationMs > 0 ? parseFloat((avgDurationMs / 1000).toFixed(1)) : 0,
      displaySuffix: avgDurationMs > 0 ? 's' : '',
      displayDecimals: avgDurationMs > 0 ? 1 : 0,
      icon: Clock,
      iconBg: 'bg-amber-500/10 border-amber-500/20',
      iconColor: 'text-amber-400',
      accentGlow: 'bg-amber-500/20',
    },
    {
      label: 'Queued',
      tooltip: 'Runs waiting to start in the pipeline queue',
      rawValue: queued,
      icon: ListChecks,
      iconBg: 'bg-sky-500/10 border-sky-500/20',
      iconColor: 'text-sky-400',
      accentGlow: 'bg-sky-500/20',
    },
    {
      label: 'Running',
      tooltip: 'Runs actively being processed right now',
      rawValue: running,
      icon: Loader,
      iconBg: 'bg-purple-500/10 border-purple-500/20',
      iconColor: 'text-purple-400',
      animate: running > 0 ? 'animate-spin' : '',
      accentGlow: 'bg-purple-500/20',
    },
    {
      label: 'Failed',
      tooltip: 'Runs that encountered errors or were aborted',
      rawValue: failed,
      icon: XCircle,
      iconBg: 'bg-rose-500/10 border-rose-500/20',
      iconColor: 'text-rose-400',
      accentGlow: 'bg-rose-500/20',
    },
  ]

  return (
    <div className="grid gap-4 grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
      {stats.map((stat) => {
        const Icon = stat.icon
        const isEmpty = stat.rawValue === 0 && stat.displaySuffix !== '%'

        return (
          <Tooltip key={stat.label} content={stat.tooltip} placement="bottom">
            <div className="glass-card glass-card-hover rounded-xl p-4 flex flex-col gap-3 group relative overflow-hidden w-full cursor-default">
              {/* Background glow on hover */}
              <div
                className={cn(
                  'absolute -right-6 -bottom-6 w-16 h-16 rounded-full blur-2xl opacity-10 transition-opacity duration-300 group-hover:opacity-25',
                  stat.accentGlow
                )}
              />

              <div className="flex items-center justify-between">
                <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">
                  {stat.label}
                </span>
                <div
                  className={cn(
                    'w-8 h-8 rounded-lg flex items-center justify-center border shadow-inner',
                    stat.iconBg
                  )}
                >
                  <Icon className={cn('w-4 h-4', stat.iconColor, stat.animate)} />
                </div>
              </div>

              <span className="text-2xl font-extrabold tracking-tight text-foreground">
                {isEmpty ? (
                  '—'
                ) : (
                  <AnimatedCounter
                    value={stat.rawValue}
                    suffix={stat.displaySuffix}
                    decimals={stat.displayDecimals ?? 0}
                    duration={700}
                  />
                )}
              </span>
            </div>
          </Tooltip>
        )
      })}
    </div>
  )
}
