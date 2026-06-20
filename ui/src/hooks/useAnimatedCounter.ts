import { useEffect, useRef, useState } from 'react'

interface UseAnimatedCounterOptions {
  /**
   * Animation duration in milliseconds.
   * @default 600
   */
  duration?: number
  /**
   * Easing function for the animation.
   * Receives a progress value [0, 1] and returns an eased value [0, 1].
   */
  easing?: (t: number) => number
}

/**
 * easeOutQuart — smooth deceleration curve for numeric counters
 */
function easeOutQuart(t: number): number {
  return 1 - Math.pow(1 - t, 4)
}

/**
 * useAnimatedCounter
 *
 * Animates a numeric value from its previous to its new state using
 * requestAnimationFrame. Returns the current interpolated display value.
 * Zero external dependencies.
 *
 * @example
 * const displayed = useAnimatedCounter(stats.total, { duration: 800 })
 * <span>{displayed}</span>
 */
export function useAnimatedCounter(
  target: number,
  { duration = 600, easing = easeOutQuart }: UseAnimatedCounterOptions = {}
): number {
  const [displayed, setDisplayed] = useState(target)
  const startValueRef = useRef(target)
  const startTimeRef = useRef<number | null>(null)
  const rafRef = useRef<number | null>(null)
  const prevTargetRef = useRef(target)

  useEffect(() => {
    // Skip animation on first mount (avoid 0→value flash on load)
    if (prevTargetRef.current === target) return

    startValueRef.current = prevTargetRef.current
    prevTargetRef.current = target
    startTimeRef.current = null

    if (rafRef.current) cancelAnimationFrame(rafRef.current)

    const animate = (timestamp: number) => {
      if (startTimeRef.current === null) startTimeRef.current = timestamp
      const elapsed = timestamp - startTimeRef.current
      const progress = Math.min(elapsed / duration, 1)
      const easedProgress = easing(progress)
      const current = startValueRef.current + (target - startValueRef.current) * easedProgress

      setDisplayed(Math.round(current))

      if (progress < 1) {
        rafRef.current = requestAnimationFrame(animate)
      }
    }

    rafRef.current = requestAnimationFrame(animate)

    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
    }
  }, [target, duration, easing])

  return displayed
}
