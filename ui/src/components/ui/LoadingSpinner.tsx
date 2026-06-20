import { cn } from '@/lib/utils'

type SpinnerSize = 'sm' | 'md' | 'lg' | 'xl'

interface LoadingSpinnerProps {
  size?: SpinnerSize
  className?: string
  /** Screen-reader label */
  label?: string
}

const sizeMap: Record<SpinnerSize, string> = {
  sm: 'h-4 w-4 border-[1.5px]',
  md: 'h-6 w-6 border-2',
  lg: 'h-8 w-8 border-2',
  xl: 'h-12 w-12 border-[3px]',
}

/**
 * LoadingSpinner
 *
 * A simple, accessible loading indicator.
 * Used by `withAsync` and pages for consistent loading UX.
 *
 * @example
 * <LoadingSpinner size="lg" />
 * <LoadingSpinner size="sm" label="Fetching runs..." />
 */
export function LoadingSpinner({
  size = 'md',
  className,
  label = 'Loading…',
}: LoadingSpinnerProps) {
  return (
    <div
      role="status"
      aria-label={label}
      className={cn(
        'rounded-full border-border/30 border-t-primary animate-spin',
        sizeMap[size],
        className
      )}
    />
  )
}
