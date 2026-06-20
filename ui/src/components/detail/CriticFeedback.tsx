import type { AgentState } from '@/types/events'
import { cn } from '@/lib/utils'

interface CriticFeedbackProps {
  agent: AgentState
}

interface CriticOutput {
  score?: number
  approved?: boolean
  rationale?: string
  issues?: string[]
}

function parseCriticOutput(summary: string | undefined): CriticOutput | null {
  if (!summary) return null
  try {
    return JSON.parse(summary) as CriticOutput
  } catch {
    return null
  }
}

export function CriticFeedback({ agent }: CriticFeedbackProps) {
  const feedback = parseCriticOutput(agent.output_summary)
  if (!feedback) {
    if (!agent.output_summary) return null
    return (
      <section className="space-y-3 animate-in fade-in duration-200">
        <h4 className="text-xs font-medium uppercase text-muted-foreground">Critic Feedback</h4>
        <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 dark:bg-amber-500/10 p-4 shadow-sm">
          <pre className="text-xs whitespace-pre-wrap text-amber-700 dark:text-amber-400 font-mono leading-relaxed break-words shadow-inner">
            {agent.output_summary}
          </pre>
        </div>
      </section>
    )
  }

  return (
    <section className="space-y-3">
      <h4 className="text-xs font-medium uppercase text-muted-foreground">Critic Feedback</h4>

      <div className="flex items-center gap-3">
        {feedback.score != null && (
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-semibold">{feedback.score}</span>
            <span className="text-xs text-muted-foreground">/ 10</span>
          </div>
        )}
        {feedback.approved != null && (
          <span
            className={cn(
              'rounded-full border px-2 py-0.5 text-xs font-medium',
              feedback.approved
                ? 'border-emerald-500/20 dark:border-emerald-500/10 bg-emerald-500/5 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-400'
                : 'border-amber-500/20 dark:border-amber-500/10 bg-amber-500/5 dark:bg-amber-500/10 text-amber-700 dark:text-amber-400'
            )}
          >
            {feedback.approved ? 'Approved' : 'Needs Revision'}
          </span>
        )}
      </div>

      {feedback.rationale && <p className="text-sm text-muted-foreground">{feedback.rationale}</p>}

      {feedback.issues && feedback.issues.length > 0 && (
        <ul className="space-y-1 pl-4 text-sm text-muted-foreground list-disc">
          {feedback.issues.map((issue, i) => (
            <li key={i}>{issue}</li>
          ))}
        </ul>
      )}
    </section>
  )
}
