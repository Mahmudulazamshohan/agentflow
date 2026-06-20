import { Link, useLocation } from 'react-router-dom'
import { LayoutDashboard, BookOpen, Settings } from 'lucide-react'
import { cn } from '@/lib/utils'
import { usePipelineContext } from '@/store/pipeline-context'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/kb', label: 'Knowledge Base', icon: BookOpen },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Sidebar() {
  const location = useLocation()
  const { state } = usePipelineContext()
  const activeCount = Object.values(state.runs).filter((r) =>
    ['queued', 'running'].includes(r.status)
  ).length

  return (
    <aside className="hidden w-56 shrink-0 border-r border-border/30 bg-card/25 backdrop-blur-md md:flex flex-col">
      <nav className="flex flex-col gap-1.5 p-4 flex-1">
        {navItems.map((item) => {
          const Icon = item.icon
          const isActive =
            item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to)
          return (
            <Link
              key={item.to}
              to={item.to}
              className={cn(
                'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-all duration-200 border-l-2',
                isActive
                  ? 'bg-primary/5 border-indigo-500 text-foreground font-semibold'
                  : 'border-transparent text-muted-foreground hover:bg-muted/40 hover:text-foreground active:scale-[0.98]'
              )}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
              {item.to === '/' && activeCount > 0 && (
                <span className="ml-auto rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 px-2 py-0.5 text-[9px] font-mono font-bold animate-pulse">
                  {activeCount}
                </span>
              )}
            </Link>
          )
        })}
      </nav>
      <div className="border-t border-border/20 p-4 bg-muted/10">
        <div className="flex items-center gap-2.5 text-xs text-muted-foreground/80 font-medium">
          <span
            className={cn(
              'h-2 w-2 rounded-full relative flex items-center justify-center',
              state.connectionStatus === 'connected' && 'bg-green-500',
              state.connectionStatus === 'reconnecting' && 'bg-yellow-500 animate-pulse',
              state.connectionStatus === 'disconnected' && 'bg-red-500'
            )}
          >
            {state.connectionStatus === 'reconnecting' && (
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-yellow-400 opacity-75" />
            )}
          </span>
          <span className="capitalize">{state.connectionStatus}</span>
        </div>
      </div>
    </aside>
  )
}
