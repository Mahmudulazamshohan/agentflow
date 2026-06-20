import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePipelineContext } from '@/store/pipeline-context'
import { useModelsQuery, useGenerateRunMutation } from '@/hooks/use-api'

interface NewRunDialogProps {
  open: boolean
  onClose: () => void
}

export function NewRunDialog({ open, onClose }: NewRunDialogProps) {
  const [topic, setTopic] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [selectedModel, setSelectedModel] = useState<string>('')
  const [force, setForce] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const { state } = usePipelineContext()
  const disconnected = state.connectionStatus === 'disconnected'

  const { data: modelsData, isLoading: modelsLoading } = useModelsQuery()
  const generateMutation = useGenerateRunMutation()

  const models = modelsData?.models ?? []
  const submitting = generateMutation.isPending

  useEffect(() => {
    if (open) {
      setTopic('')
      setError(null)
      setForce(false)
      setTimeout(() => inputRef.current?.focus(), 50)
      if (modelsData?.current) {
        setSelectedModel(modelsData.current)
      }
    }
  }, [open, modelsData])

  if (!open) return null

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const trimmed = topic.trim()
    if (!trimmed) return

    setError(null)
    try {
      const data = await generateMutation.mutateAsync({
        topic: trimmed,
        model: selectedModel || undefined,
        force,
      })
      onClose()
      navigate(`/run/${data.run_id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start run')
    }
  }

  const formatSize = (bytes: number) => {
    if (!bytes) return ''
    const gb = bytes / 1e9
    return gb >= 1 ? ` · ${gb.toFixed(1)}GB` : ` · ${(bytes / 1e6).toFixed(0)}MB`
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className="relative z-10 w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-2xl">
        <div className="flex items-start justify-between mb-4">
          <div>
            <h2 className="text-lg font-semibold">New Pipeline Run</h2>
            <p className="text-sm text-muted-foreground mt-0.5">
              Generate a knowledge base article.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M6 18L18 6M6 6l12 12"
              />
            </svg>
          </button>
        </div>

        {disconnected && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-sm text-red-600 dark:text-red-400">
            <svg
              className="w-4 h-4 flex-shrink-0"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
              />
            </svg>
            Not connected to server. Runs may not start.
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs font-medium text-muted-foreground mb-1.5 block">Topic</label>
            <input
              ref={inputRef}
              type="text"
              value={topic}
              onChange={(e) => {
                setTopic(e.target.value)
                setError(null)
              }}
              onKeyDown={(e) => e.key === 'Escape' && onClose()}
              placeholder="e.g. Python asyncio patterns"
              className="w-full rounded-lg border border-border bg-background px-4 py-2.5 text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/50"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-muted-foreground mb-1.5 block">
              Model
              {modelsLoading && (
                <span className="ml-2 text-[10px] text-muted-foreground/60">loading…</span>
              )}
            </label>
            {models.length > 0 ? (
              <select
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-4 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-primary/50"
              >
                {models.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name}
                    {formatSize(m.size)}
                  </option>
                ))}
              </select>
            ) : (
              <input
                type="text"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                placeholder="e.g. qwen3.5:9b"
                className="w-full rounded-lg border border-border bg-background px-4 py-2.5 text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/50"
              />
            )}
            <p className="mt-1 text-xs text-muted-foreground">
              Pipeline will run: researcher → synthesizer → critic → writer
            </p>
          </div>

          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={force}
              onChange={(e) => setForce(e.target.checked)}
              className="rounded border-border accent-primary"
            />
            <span className="text-xs text-muted-foreground">
              Overwrite existing output (force)
            </span>
          </label>

          {error && (
            <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-sm text-red-600 dark:text-red-400">
              <svg
                className="w-4 h-4 flex-shrink-0"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
              {error}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-4 py-2 text-sm text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!topic.trim() || submitting}
              className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50 disabled:pointer-events-none transition-colors"
            >
              {submitting && (
                <svg className="w-3.5 h-3.5 animate-spin" fill="none" viewBox="0 0 24 24">
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                </svg>
              )}
              {submitting ? 'Starting…' : 'Generate'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
