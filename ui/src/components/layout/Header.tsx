import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Sun, Moon } from 'lucide-react'
import { NewRunDialog } from '@/components/dashboard/NewRunDialog'
import { usePipelineContext } from '@/store/pipeline-context'
import { useTheme } from '@/store/theme-context'
import { cn } from '@/lib/utils'

export function Header() {
  const [showNewRun, setShowNewRun] = useState(false)
  const navigate = useNavigate()
  const { state } = usePipelineContext()
  const { connectionStatus } = state
  const { theme, toggleTheme } = useTheme()

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === 'n') {
        e.preventDefault()
        setShowNewRun(true)
      }
      if (e.key === 'Escape') {
        setShowNewRun(false)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  return (
    <>
      <header className="flex h-14 items-center justify-between border-b border-border/30 bg-card/30 backdrop-blur-md px-6 relative z-30">
        <button
          onClick={() => navigate('/')}
          className="flex items-center gap-2.5 hover:opacity-90 transition-all active:scale-[0.98]"
        >
          <div className="relative w-7 h-7 rounded-lg bg-gradient-to-br from-indigo-500 via-purple-600 to-pink-500 flex items-center justify-center shadow-md shadow-indigo-500/10">
            <span className="text-white text-[11px] font-extrabold tracking-wider">AS</span>
          </div>
          <h1 className="text-sm font-bold tracking-tight bg-gradient-to-r from-foreground via-foreground/90 to-foreground/80 bg-clip-text">
            Agentflow
          </h1>
        </button>

        <div className="flex items-center gap-3">
          <span
            className={cn(
              'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider border',
              connectionStatus === 'connected' &&
                'bg-emerald-500/5 dark:bg-green-500/10 border-emerald-500/20 dark:border-green-500/10 text-emerald-700 dark:text-green-400',
              connectionStatus === 'reconnecting' &&
                'bg-amber-500/5 dark:bg-yellow-500/10 border-amber-500/20 dark:border-yellow-500/10 text-amber-700 dark:text-yellow-400',
              connectionStatus === 'disconnected' &&
                'bg-rose-500/5 dark:bg-red-500/10 border-rose-500/20 dark:border-red-500/10 text-rose-600 dark:text-red-400'
            )}
          >
            <span
              className={cn(
                'w-1.5 h-1.5 rounded-full relative flex items-center justify-center',
                connectionStatus === 'connected' && 'bg-emerald-500 dark:bg-green-400',
                connectionStatus === 'reconnecting' &&
                  'bg-amber-500 dark:bg-yellow-400 animate-pulse',
                connectionStatus === 'disconnected' && 'bg-rose-500 dark:bg-red-400'
              )}
            >
              {connectionStatus === 'reconnecting' && (
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-yellow-400 opacity-75" />
              )}
            </span>
            <span>{connectionStatus}</span>
          </span>

          <div className="flex items-center gap-1.5">
            <button
              onClick={toggleTheme}
              className="rounded-lg p-2 text-muted-foreground hover:text-foreground hover:bg-muted/40 transition-colors border border-border/40 bg-muted/10 cursor-pointer flex items-center justify-center"
              title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            >
              {theme === 'dark' ? (
                <Sun className="w-3.5 h-3.5 text-amber-400" />
              ) : (
                <Moon className="w-3.5 h-3.5 text-indigo-600" />
              )}
            </button>
            <button
              onClick={() => setShowNewRun(true)}
              className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500 transition-all duration-200 active:scale-95 shadow-md shadow-indigo-600/10 border border-indigo-500/30 cursor-pointer"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2.5}
                  d="M12 4v16m8-8H4"
                />
              </svg>
              <span>New Run</span>
            </button>
            <kbd className="hidden sm:inline-flex items-center gap-0.5 rounded border border-border/40 bg-muted/50 px-1.5 py-1 text-[8px] font-mono text-muted-foreground">
              ⌘N
            </kbd>
          </div>
        </div>
      </header>
      <NewRunDialog open={showNewRun} onClose={() => setShowNewRun(false)} />
    </>
  )
}
