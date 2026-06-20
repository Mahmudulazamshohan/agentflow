import { useEffect, useRef, useState, type ComponentType } from 'react'

type MountState = 'entering' | 'entered' | 'exiting' | 'exited'

interface WithAnimatedMountOptions {
  /**
   * Duration in ms for enter and exit transitions.
   * @default 300
   */
  duration?: number
  /**
   * Extra CSS class(es) applied to the wrapper div.
   */
  className?: string
}

/**
 * withAnimatedMount — Higher-Order Component
 *
 * Adds a CSS `data-state` attribute driven enter/exit animation to any
 * component. Works with Tailwind's `data-[state=entered]:` variants or
 * plain CSS `[data-state="entering"]` selectors — zero extra deps.
 *
 * Mount states cycle: exited → entering → entered → exiting → exited
 *
 * @example
 * const AnimatedCard = withAnimatedMount(Card, { duration: 250 })
 * <AnimatedCard visible={show} />
 */
export function withAnimatedMount<TProps extends object>(
  Component: ComponentType<TProps>,
  options: WithAnimatedMountOptions = {}
): ComponentType<TProps & { visible?: boolean }> {
  const { duration = 300, className = '' } = options

  function WithAnimatedMountWrapper({ visible = true, ...props }: TProps & { visible?: boolean }) {
    const [mountState, setMountState] = useState<MountState>(visible ? 'entered' : 'exited')
    const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

    useEffect(() => {
      if (timerRef.current) clearTimeout(timerRef.current)

      if (visible) {
        setMountState('entering')
        timerRef.current = setTimeout(() => setMountState('entered'), 20) // allow paint
      } else {
        setMountState('exiting')
        timerRef.current = setTimeout(() => setMountState('exited'), duration)
      }

      return () => {
        if (timerRef.current) clearTimeout(timerRef.current)
      }
    }, [visible])

    if (mountState === 'exited') return null

    return (
      <div
        data-state={mountState}
        className={className}
        style={{
          transition: `opacity ${duration}ms ease, transform ${duration}ms cubic-bezier(0.16,1,0.3,1)`,
        }}
      >
        <Component {...(props as TProps)} />
      </div>
    )
  }

  const displayName = Component.displayName || Component.name || 'Component'
  WithAnimatedMountWrapper.displayName = `withAnimatedMount(${displayName})`

  return WithAnimatedMountWrapper
}
