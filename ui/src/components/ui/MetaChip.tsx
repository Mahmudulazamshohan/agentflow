import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { ReactNode } from 'react'

interface MetaChipProps {
  icon?: LucideIcon
  label: ReactNode
  className?: string
  /** Optional ARIA label for screen readers */
  ariaLabel?: string
  /** Truncate label text after a given max-width */
  truncateAt?: string
}

/**
 * MetaChip
 *
 * Compact icon + label chip for displaying metadata such as model name,
 * duration, timestamps, and tool counts. Replaces the repetitive
 * `flex items-center gap-1 text-xs text-muted-foreground` pattern.
 *
 * @example
 * <MetaChip icon={Cpu} label="qwen3:27b" truncateAt="120px" />
 * <MetaChip icon={Clock} label="2.5s" />
 * <MetaChip icon={Calendar} label={timeAgo(run.startTime)} />
 */
export function MetaChip({ icon: Icon, label, className, ariaLabel, truncateAt }: MetaChipProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 text-xs text-muted-foreground/85 font-medium',
        className
      )}
      aria-label={ariaLabel}
    >
      {Icon && <Icon className="w-3.5 h-3.5 opacity-60 shrink-0" />}
      <span
        className={cn(truncateAt && 'truncate')}
        style={truncateAt ? { maxWidth: truncateAt } : undefined}
      >
        {label}
      </span>
    </span>
  )
}
