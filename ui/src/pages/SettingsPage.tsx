import { useConfigQuery, useHealthQuery } from '@/hooks/use-api'

export function SettingsPage() {
  const { data: config, isLoading: loading } = useConfigQuery()
  const { data: healthData } = useHealthQuery()

  const serverStatus = healthData ? 'online' : 'offline'

  return (
    <div className="space-y-6 max-w-2xl">
      <h2 className="text-2xl font-bold">Settings</h2>

      {/* Server Status */}
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="text-sm font-medium mb-3">Server Status</h3>
        <div className="flex items-center gap-2">
          <span
            className={`h-2.5 w-2.5 rounded-full ${serverStatus === 'online' ? 'bg-green-500' : 'bg-red-500'}`}
          />
          <span className="text-sm">
            {serverStatus === 'online' ? 'Server running on port 4000' : 'Server offline'}
          </span>
        </div>
      </div>

      {/* Configuration */}
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="text-sm font-medium mb-3">Pipeline Configuration</h3>
        {loading ? (
          <div className="space-y-2">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-8 rounded bg-muted animate-pulse" />
            ))}
          </div>
        ) : config ? (
          <div className="space-y-3">
            <ConfigRow label="Provider" value={config.provider} />
            <ConfigRow label="Model" value={config.model_name} />
            <ConfigRow label="Temperature" value={String(config.temperature)} />
            <ConfigRow label="Critic Threshold" value={String(config.critic_threshold)} />
            <ConfigRow label="Max Retries" value={String(config.max_retries)} />
            <ConfigRow label="Output Directory" value={config.output_dir} />
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            Could not load configuration. Ensure server is running.
          </p>
        )}
      </div>

      {/* Keyboard Shortcuts */}
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="text-sm font-medium mb-3">Keyboard Shortcuts</h3>
        <div className="space-y-2">
          <ShortcutRow keys={['⌘', 'K']} description="Open command palette" />
          <ShortcutRow keys={['⌘', 'N']} description="New pipeline run" />
          <ShortcutRow keys={['Esc']} description="Close dialogs" />
        </div>
      </div>

      {/* About */}
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="text-sm font-medium mb-2">About</h3>
        <p className="text-sm text-muted-foreground">
          Agentflow Visualizer — Real-time pipeline monitoring for multi-agent knowledge
          generation.
        </p>
        <p className="text-xs text-muted-foreground mt-2">
          React 19 · Socket.IO · TailwindCSS · React Flow
        </p>
      </div>
    </div>
  )
}

function ConfigRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between py-1.5 border-b border-border/50 last:border-0">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className="text-sm font-mono bg-muted px-2 py-0.5 rounded">{value}</span>
    </div>
  )
}

function ShortcutRow({ keys, description }: { keys: string[]; description: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm text-muted-foreground">{description}</span>
      <div className="flex gap-1">
        {keys.map((key) => (
          <kbd
            key={key}
            className="rounded border border-border bg-muted px-1.5 py-0.5 text-xs font-mono"
          >
            {key}
          </kbd>
        ))}
      </div>
    </div>
  )
}
