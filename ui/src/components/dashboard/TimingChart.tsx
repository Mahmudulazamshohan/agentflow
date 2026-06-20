import type { PipelineRun } from '@/types/events'

interface TimingChartProps {
  run: PipelineRun
}

export function TimingChart({ run }: TimingChartProps) {
  const agents = Object.values(run.agents).filter((a) => a.duration_ms != null)
  if (agents.length === 0) return null

  const maxDuration = Math.max(...agents.map((a) => a.duration_ms ?? 0))

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-1">
        <h4 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
          Stage Execution Times
        </h4>
        <p className="text-xs text-muted-foreground/75">
          Detailed performance breakdown of the latest successful run:{' '}
          <span className="font-semibold text-foreground">"{run.topic}"</span>
        </p>
      </div>
      <div className="space-y-3 pt-1">
        {agents.map((agent) => {
          const pct = maxDuration > 0 ? ((agent.duration_ms ?? 0) / maxDuration) * 100 : 0
          return (
            <div key={agent.name} className="flex items-center gap-3 group">
              <span className="w-24 truncate text-xs font-bold text-muted-foreground capitalize group-hover:text-foreground transition-colors duration-200">
                {agent.name}
              </span>
              <div className="relative h-3.5 flex-1 rounded bg-muted/20 border border-border/30 overflow-hidden shadow-inner">
                <div
                  className="absolute inset-y-0 left-0 rounded bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 transition-all duration-700 ease-out group-hover:brightness-110"
                  style={{ width: `${pct}%` }}
                />
              </div>
              <span className="w-14 text-right text-xs font-semibold text-muted-foreground group-hover:text-foreground transition-colors duration-200 font-mono">
                {((agent.duration_ms ?? 0) / 1000).toFixed(2)}s
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
