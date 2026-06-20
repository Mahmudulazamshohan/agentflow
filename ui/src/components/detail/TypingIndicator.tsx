export function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-muted/50">
      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary/60 [animation-delay:0ms]" />
      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary/60 [animation-delay:150ms]" />
      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary/60 [animation-delay:300ms]" />
    </div>
  )
}
