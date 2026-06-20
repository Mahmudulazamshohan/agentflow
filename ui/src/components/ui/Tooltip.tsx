import { useState, useRef, useCallback, type ReactNode, type CSSProperties } from 'react'
import { cn } from '@/lib/utils'

type TooltipPlacement = 'top' | 'bottom' | 'left' | 'right'

interface TooltipProps {
  content: ReactNode
  children: ReactNode
  placement?: TooltipPlacement
  delay?: number
  className?: string
  contentClassName?: string
  disabled?: boolean
}

const PLACEMENT_STYLES: Record<TooltipPlacement, CSSProperties> = {
  top: {
    bottom: '100%',
    left: '50%',
    transform: 'translateX(-50%)',
    marginBottom: 6,
  },
  bottom: {
    top: '100%',
    left: '50%',
    transform: 'translateX(-50%)',
    marginTop: 6,
  },
  left: {
    right: '100%',
    top: '50%',
    transform: 'translateY(-50%)',
    marginRight: 6,
  },
  right: {
    left: '100%',
    top: '50%',
    transform: 'translateY(-50%)',
    marginLeft: 6,
  },
}

/**
 * Tooltip
 *
 * Lightweight hover tooltip — zero external deps, CSS positioned.
 * Replaces `title=""` attributes with a styled, accessible alternative.
 * Supports configurable placement and show delay.
 *
 * @example
 * <Tooltip content="Delete this run">
 *   <button><TrashIcon /></button>
 * </Tooltip>
 *
 * <Tooltip content="Copy ID" placement="right" delay={500}>
 *   <code>{run.run_id}</code>
 * </Tooltip>
 */
export function Tooltip({
  content,
  children,
  placement = 'top',
  delay = 300,
  className,
  contentClassName,
  disabled = false,
}: TooltipProps) {
  const [visible, setVisible] = useState(false)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const show = useCallback(() => {
    if (disabled) return
    timerRef.current = setTimeout(() => setVisible(true), delay)
  }, [delay, disabled])

  const hide = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current)
    setVisible(false)
  }, [])

  return (
    <span
      className={cn('relative inline-flex', className)}
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
    >
      {children}

      {visible && !disabled && (
        <span
          role="tooltip"
          style={{
            ...PLACEMENT_STYLES[placement],
            position: 'absolute',
            zIndex: 50,
            pointerEvents: 'none',
            whiteSpace: 'nowrap',
          }}
          className={cn(
            'rounded-md bg-popover border border-border/40 px-2.5 py-1.5 text-[11px] font-semibold text-popover-foreground shadow-xl shadow-black/30',
            'animate-in fade-in zoom-in-95 duration-150',
            contentClassName
          )}
        >
          {content}
        </span>
      )}
    </span>
  )
}
