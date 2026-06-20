import { useAnimatedCounter } from '@/hooks/useAnimatedCounter'
import { cn } from '@/lib/utils'

interface AnimatedCounterProps {
  /** The target numeric value to animate to. */
  value: number
  /** Optional prefix (e.g. "$") rendered before the number. */
  prefix?: string
  /** Optional suffix (e.g. "%" or "s") rendered after the number. */
  suffix?: string
  /** Animation duration in milliseconds. @default 600 */
  duration?: number
  /** Extra CSS classes applied to the outer span. */
  className?: string
  /** Decimal places for the rendered value. @default 0 */
  decimals?: number
}

/**
 * AnimatedCounter
 *
 * Renders a numeric value that smoothly animates between changes using
 * `useAnimatedCounter`. Ideal for dashboard stat cards.
 *
 * @example
 * <AnimatedCounter value={42} suffix="%" className="text-2xl font-bold" />
 * <AnimatedCounter value={3.7} suffix="s" decimals={1} duration={800} />
 */
export function AnimatedCounter({
  value,
  prefix,
  suffix,
  duration = 600,
  className,
  decimals = 0,
}: AnimatedCounterProps) {
  const displayed = useAnimatedCounter(value, { duration })

  const formatted =
    decimals > 0 ? (value + (displayed - value)).toFixed(decimals) : String(displayed)

  return (
    <span className={cn('tabular-nums', className)}>
      {prefix}
      {decimals > 0 ? parseFloat(formatted).toFixed(decimals) : displayed}
      {suffix}
    </span>
  )
}
