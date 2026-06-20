import { useCallback, useRef, useState } from 'react'

interface UseConfirmActionOptions {
  /**
   * If provided, the confirmation will auto-cancel after this many ms
   * of inactivity. Prevents stuck "Confirm" buttons.
   * @default 4000
   */
  timeoutMs?: number
}

interface UseConfirmActionReturn {
  /** Whether the action is waiting for confirmation. */
  confirming: boolean
  /** Call once to enter confirm mode, call again to execute the action. */
  confirm: (e?: React.MouseEvent) => void
  /** Cancel confirm mode without executing the action. */
  cancel: (e?: React.MouseEvent) => void
}

/**
 * useConfirmAction
 *
 * Encapsulates the two-step confirm → execute pattern used in destructive
 * actions (e.g. delete buttons). Replaces ad-hoc `confirming` state in RunCard.
 *
 * @example
 * const { confirming, confirm, cancel } = useConfirmAction(() => deleteRun(id))
 * <button onClick={confirm}>{confirming ? 'Really delete?' : 'Delete'}</button>
 * {confirming && <button onClick={cancel}>Cancel</button>}
 */
export function useConfirmAction(
  action: () => void,
  { timeoutMs = 4000 }: UseConfirmActionOptions = {}
): UseConfirmActionReturn {
  const [confirming, setConfirming] = useState(false)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const clearTimer = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }, [])

  const confirm = useCallback(
    (e?: React.MouseEvent) => {
      e?.stopPropagation()
      if (!confirming) {
        setConfirming(true)
        timerRef.current = setTimeout(() => {
          setConfirming(false)
        }, timeoutMs)
        return
      }
      clearTimer()
      setConfirming(false)
      action()
    },
    [confirming, action, clearTimer, timeoutMs]
  )

  const cancel = useCallback(
    (e?: React.MouseEvent) => {
      e?.stopPropagation()
      clearTimer()
      setConfirming(false)
    },
    [clearTimer]
  )

  return { confirming, confirm, cancel }
}
