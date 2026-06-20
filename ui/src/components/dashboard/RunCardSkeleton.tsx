export function RunCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-card p-4 animate-pulse">
      <div className="flex items-start justify-between gap-2">
        <div className="h-5 w-32 rounded bg-muted" />
        <div className="h-5 w-16 rounded-full bg-muted" />
      </div>
      <div className="mt-2 h-3 w-24 rounded bg-muted" />
      <div className="mt-3 h-3 w-20 rounded bg-muted" />
    </div>
  )
}
