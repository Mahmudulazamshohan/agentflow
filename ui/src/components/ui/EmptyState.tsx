import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { ReactNode } from 'react'

type EmptyStateVariant = 'default' | 'error' | 'search'

interface EmptyStateProps {
  icon?: LucideIcon
  title: string
  description?: string
  action?: ReactNode
  variant?: EmptyStateVariant
  className?: string
}

const variantStyles: Record<
  EmptyStateVariant,
  { iconBg: string; iconColor: string; borderStyle: string }
> = {
  default: {
    iconBg: 'bg-indigo-500/10 border-indigo-500/20',
    iconColor: 'text-indigo-400',
    borderStyle: 'border-dashed border-border/40',
  },
  error: {
    iconBg: 'bg-rose-500/10 border-rose-500/20',
    iconColor: 'text-rose-400',
    borderStyle: 'border-dashed border-rose-500/20',
  },
  search: {
    iconBg: 'bg-muted/40 border-border/40',
    iconColor: 'text-muted-foreground',
    borderStyle: 'border-dashed border-border/40',
  },
}

/**
 * EmptyState
 *
 * Reusable empty / zero-results / error state UI. Replaces duplicated
 * empty-state JSX in DashboardPage and other pages.
 *
 * @example
 * <EmptyState
 *   icon={Rocket}
 *   title="No pipeline runs yet"
 *   description="Click New Run to start."
 *   action={<button onClick={onNewRun}>New Run</button>}
 * />
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  variant = 'default',
  className,
}: EmptyStateProps) {
  const styles = variantStyles[variant]

  return (
    <div
      className={cn(
        'rounded-xl border p-10 text-center bg-card/20 backdrop-blur-sm',
        styles.borderStyle,
        className
      )}
    >
      {Icon && (
        <div
          className={cn(
            'w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-4 border',
            styles.iconBg
          )}
        >
          <Icon className={cn('w-5 h-5', styles.iconColor)} />
        </div>
      )}
      <h3 className="font-semibold text-base mb-1 text-foreground">{title}</h3>
      {description && (
        <p className="text-sm text-muted-foreground max-w-xs mx-auto">{description}</p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
