import { cn } from '@/lib/utils'
import type { PipelineStatus, AgentStatus } from '@/types/events'

/** Canonical status token — covers both PipelineStatus and AgentStatus */
export type StatusToken = PipelineStatus | AgentStatus | 'idle' | 'active' | 'error'

type BadgeSize = 'xs' | 'sm' | 'md'

interface StatusBadgeProps {
  status: StatusToken
  size?: BadgeSize
  className?: string
  /** Suppress the animated dot (e.g. in compact lists) */
  noAnimation?: boolean
}

interface StatusStyle {
  label: string
  dotClass: string
  badgeClass: string
}

const STATUS_CONFIG: Record<string, StatusStyle> = {
  queued: {
    label: 'Queued',
    dotClass: 'bg-sky-400',
    badgeClass: 'bg-sky-500/10 text-sky-300 border-sky-500/20',
  },
  running: {
    label: 'Running',
    dotClass: 'bg-indigo-400 animate-pulse',
    badgeClass: 'bg-indigo-500/10 text-indigo-300 border-indigo-500/20',
  },
  active: {
    label: 'Active',
    dotClass: 'bg-indigo-400 animate-pulse',
    badgeClass: 'bg-indigo-500/10 text-indigo-300 border-indigo-500/20',
  },
  completed: {
    label: 'Completed',
    dotClass: 'bg-emerald-400',
    badgeClass: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20',
  },
  failed: {
    label: 'Failed',
    dotClass: 'bg-rose-400',
    badgeClass: 'bg-rose-500/10 text-rose-300 border-rose-500/20',
  },
  error: {
    label: 'Error',
    dotClass: 'bg-rose-400',
    badgeClass: 'bg-rose-500/10 text-rose-300 border-rose-500/20',
  },
  cancelled: {
    label: 'Cancelled',
    dotClass: 'bg-amber-400',
    badgeClass: 'bg-amber-500/10 text-amber-300 border-amber-500/20',
  },
  idle: {
    label: 'Idle',
    dotClass: 'bg-border',
    badgeClass: 'bg-muted/40 text-muted-foreground border-border/40',
  },
}

const SIZE_CLASS: Record<BadgeSize, string> = {
  xs: 'px-1.5 py-0.5 text-[9px]',
  sm: 'px-2 py-0.5 text-[10px]',
  md: 'px-2.5 py-1 text-xs',
}

const DOT_SIZE_CLASS: Record<BadgeSize, string> = {
  xs: 'w-1 h-1',
  sm: 'w-1.5 h-1.5',
  md: 'w-2 h-2',
}

/**
 * StatusBadge
 *
 * Canonical status pill used across RunCard, FlowGraphPage, and any
 * other component that needs to display a run or agent status.
 * Single source of truth for label + colour mapping.
 *
 * @example
 * <StatusBadge status="completed" />
 * <StatusBadge status="running" size="sm" />
 * <StatusBadge status="failed" noAnimation />
 */
export function StatusBadge({
  status,
  size = 'sm',
  className,
  noAnimation = false,
}: StatusBadgeProps) {
  const config = STATUS_CONFIG[status] ?? STATUS_CONFIG.idle
  const dotClass = noAnimation
    ? config.dotClass.replace('animate-pulse', '').trim()
    : config.dotClass

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border font-bold uppercase tracking-wider',
        SIZE_CLASS[size],
        config.badgeClass,
        className
      )}
      aria-label={`Status: ${config.label}`}
    >
      <span className={cn('rounded-full shrink-0', DOT_SIZE_CLASS[size], dotClass)} />
      {config.label}
    </span>
  )
}
