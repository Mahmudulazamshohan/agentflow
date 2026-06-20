import { Handle, Position, type NodeProps } from '@xyflow/react'
import { cn } from '@/lib/utils'
import type { AgentStatus } from '@/types/events'
import { type AgentColor } from '@/lib/agent-colors'
import { CheckCircle2, AlertCircle, Clock, Wrench, Cpu, Zap, Brain } from 'lucide-react'
import { useState, useEffect, useRef } from 'react'

interface AgentNodeData {
  name: string
  status: AgentStatus
  duration_ms?: number
  selected?: boolean
  color: AgentColor
  stageIndex: number
  totalStages: number
  model_name?: string
  tools?: string[]
  startTime?: string
  runModelName?: string
  thinking_enabled?: boolean
}

function getHandleStyle(isIdle: boolean, isActive: boolean, color: AgentColor) {
  return {
    width: 12,
    height: 12,
    borderWidth: 2,
    borderStyle: 'solid' as const,
    borderColor: isIdle ? 'hsl(var(--card))' : `${color.base}55`,
    background: isIdle ? 'hsl(var(--muted-foreground) / 0.9)' : color.base,
    boxShadow: isActive
      ? `0 0 0 2px hsl(var(--background)), 0 0 12px 3px ${color.base}55`
      : `0 0 0 2px hsl(var(--background)), 0 0 0 1px ${isIdle ? 'hsl(var(--border) / 0.55)' : `${color.base}35`}`,
    opacity: 1,
    zIndex: 30,
  }
}

function formatDuration(ms: number): string {
  const totalSecs = Math.floor(ms / 1000)
  if (totalSecs < 60) return `${totalSecs}s`
  const mins = Math.floor(totalSecs / 60)
  const secs = totalSecs % 60
  if (mins < 60) return `${mins}m ${secs}s`
  return `${Math.floor(mins / 60)}h ${mins % 60}m`
}

/** Animated SVG spinner ring with color and dual arcs */
function PulseRing({ color, size = 52 }: { color: AgentColor; size?: number }) {
  const r = (size - 4) / 2
  const cx = size / 2
  const cy = size / 2
  const circumference = 2 * Math.PI * r

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      className="absolute inset-0"
      style={{ animation: 'spin 2s linear infinite' }}
    >
      {/* Track */}
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill="none"
        stroke={color.base}
        strokeWidth="1.5"
        strokeOpacity="0.12"
      />
      {/* Active arc */}
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill="none"
        stroke={color.base}
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray={`${circumference * 0.28} ${circumference * 0.72}`}
        strokeOpacity="0.9"
        style={{ transformOrigin: 'center', transform: 'rotate(-90deg)' }}
      />
    </svg>
  )
}

/** Orbiting dot for active agents */
function OrbitDot({ color }: { color: AgentColor }) {
  return (
    <div
      className="absolute inset-0 flex items-center justify-center pointer-events-none"
      style={{ animation: 'spin 1.4s linear infinite' }}
    >
      <div
        className="absolute w-1.5 h-1.5 rounded-full shadow-lg"
        style={{
          background: color.base,
          boxShadow: `0 0 6px 2px ${color.base}60`,
          top: '-1px',
          left: '50%',
          transform: 'translateX(-50%)',
        }}
      />
    </div>
  )
}

/** Central status icon for the node */
function StatusIcon({
  status,
  color,
  size = 20,
}: {
  status: AgentStatus
  color: AgentColor
  size?: number
}) {
  const cls = `w-${size === 20 ? 5 : 4} h-${size === 20 ? 5 : 4}`

  if (status === 'completed') {
    return <CheckCircle2 className={cn(cls, 'stroke-[2]')} style={{ color: color.base }} />
  }
  if (status === 'error') {
    return <AlertCircle className={cn(cls, 'text-rose-400 stroke-[2]')} />
  }
  if (status === 'active') {
    return (
      <span
        className="w-2.5 h-2.5 rounded-full block"
        style={{
          background: color.base,
          boxShadow: `0 0 8px 2px ${color.base}80`,
          animation: 'pulse 1.2s ease-in-out infinite',
        }}
      />
    )
  }
  // idle
  return (
    <span
      className="w-2 h-2 rounded-full border-2"
      style={{ borderColor: 'hsl(var(--muted-foreground) / 0.35)' }}
    />
  )
}

/** Elapsed time counter that updates every second */
function ElapsedTimer({ startTime }: { startTime: string }) {
  const [elapsed, setElapsed] = useState(0)
  const start = useRef(new Date(startTime).getTime())

  useEffect(() => {
    const update = () => setElapsed(Math.max(0, Date.now() - start.current))
    update()
    const id = setInterval(update, 1000)
    return () => clearInterval(id)
  }, [])

  return <span className="tabular-nums">{formatDuration(elapsed)}</span>
}

export function AgentNode({ data }: NodeProps) {
  const {
    name,
    status,
    duration_ms,
    selected,
    color,
    stageIndex,
    totalStages,
    model_name,
    tools,
    startTime,
    runModelName,
    thinking_enabled,
  } = data as unknown as AgentNodeData

  const isActive = status === 'active'
  const isCompleted = status === 'completed'
  const isError = status === 'error'
  const isIdle = status === 'idle'

  const modelName = model_name || runModelName || 'Unknown'
  const resolvedTools = tools ?? []

  // Border and glow colours per status
  const borderColor = isActive
    ? `${color.base}90`
    : isCompleted
      ? `${color.base}50`
      : isError
        ? 'rgba(239,68,68,0.5)'
        : 'hsl(var(--border) / 0.25)'

  const boxShadow = isActive
    ? `0 0 0 1px ${color.base}25, 0 0 24px -4px ${color.base}50, 0 8px 24px -6px ${color.base}30`
    : isCompleted
      ? `0 0 14px -4px ${color.base}25, 0 2px 8px -2px ${color.base}10`
      : isError
        ? '0 0 16px -4px rgba(239,68,68,0.3)'
        : 'none'

  return (
    <div
      className={cn(
        'relative rounded-2xl min-w-[240px] max-w-[280px]',
        'bg-card/80 backdrop-blur-xl select-none cursor-pointer',
        'transition-all duration-300 ease-out',
        isIdle && 'opacity-60',
        isActive && 'scale-[1.02] z-10',
        selected && 'ring-2 ring-offset-2 ring-offset-background'
      )}
      style={{
        border: `1px solid ${borderColor}`,
        boxShadow,
        outline: selected ? `2px solid ${color.base}` : undefined,
        outlineOffset: selected ? '2px' : undefined,
      }}
    >
      {/* ──────────────── TOP ACCENT BAR ──────────────── */}
      <div
        className="absolute top-0 left-3 right-3 h-px rounded-full"
        style={{
          background: isIdle
            ? 'hsl(var(--border)/0.3)'
            : `linear-gradient(90deg, transparent, ${color.base}${isActive ? 'ff' : '90'}, transparent)`,
          boxShadow: isActive ? `0 0 8px 1px ${color.base}60` : undefined,
        }}
      />

      {/* ──────────────── AMBIENT GLOW BACKGROUND ──────────────── */}
      {!isIdle && (
        <div
          className="absolute inset-0 rounded-2xl pointer-events-none overflow-hidden"
          style={{
            background: `radial-gradient(ellipse at 50% 0%, ${color.base}${isActive ? '12' : '08'}, transparent 65%)`,
          }}
        />
      )}

      {/* Left handle */}
      <Handle
        type="target"
        position={Position.Left}
        className="!transition-all !duration-200"
        style={getHandleStyle(isIdle, isActive, color)}
      />

      {/* ──────────────── MAIN CONTENT ──────────────── */}
      <div className="relative p-4">
        {/* Header row: icon + name + stage badge */}
        <div className="flex items-center gap-3">
          {/* Status indicator with ring */}
          <div
            className="relative flex items-center justify-center flex-shrink-0"
            style={{ width: 40, height: 40 }}
          >
            {/* Background circle */}
            <div
              className="absolute inset-0 rounded-full transition-colors duration-300"
              style={{
                background: isIdle
                  ? 'hsl(var(--muted)/0.5)'
                  : isError
                    ? 'rgba(239,68,68,0.1)'
                    : `${color.base}15`,
                border: `1px solid ${isIdle ? 'hsl(var(--border)/0.3)' : isError ? 'rgba(239,68,68,0.3)' : `${color.base}35`}`,
              }}
            />
            {isActive && <PulseRing color={color} size={40} />}
            {isActive && <OrbitDot color={color} />}
            <StatusIcon status={status} color={color} />
          </div>

          {/* Name + meta */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <h3
                className={cn(
                  'text-sm font-bold capitalize tracking-tight leading-none',
                  isIdle ? 'text-muted-foreground/60' : 'text-foreground',
                  isError && 'text-rose-400'
                )}
              >
                {name}
              </h3>
              {/* Stage position badge */}
              <span
                className="text-[9px] font-bold rounded-full px-1.5 py-0.5 shrink-0 tabular-nums"
                style={{
                  background: `${color.base}15`,
                  color: color.base,
                  border: `1px solid ${color.base}30`,
                }}
              >
                {stageIndex + 1}/{totalStages}
              </span>
            </div>

            {/* Status line */}
            <div className="mt-1 flex items-center gap-2">
              {isActive && startTime && (
                <span
                  className={cn('text-[10px] font-semibold flex items-center gap-1', color.text)}
                >
                  <Clock className="w-2.5 h-2.5" />
                  <ElapsedTimer startTime={startTime} />
                </span>
              )}
              {isCompleted && duration_ms != null && (
                <span className="text-[10px] text-muted-foreground/70 font-mono flex items-center gap-1">
                  <Clock className="w-2.5 h-2.5 opacity-50" />
                  {formatDuration(duration_ms)}
                </span>
              )}
              {isIdle && (
                <span className="text-[10px] text-muted-foreground/40 font-medium">Waiting…</span>
              )}
              {isError && <span className="text-[10px] text-rose-400 font-semibold">Failed</span>}
            </div>
          </div>
        </div>

        {/* ──────────────── DIVIDER ──────────────── */}
        <div
          className="my-3 h-px"
          style={{
            background: `linear-gradient(90deg, ${color.base}20, hsl(var(--border)/0.15), transparent)`,
          }}
        />

        {/* ──────────────── INFO ROWS ──────────────── */}
        <div className="space-y-1.5">
          {/* Model */}
          <div className="flex items-center gap-2">
            <Cpu className="w-3 h-3 text-muted-foreground/40 flex-shrink-0" />
            <span
              className="text-[10px] font-mono text-muted-foreground/60 truncate"
              title={modelName}
            >
              {modelName}
            </span>
          </div>

          {/* Thinking mode */}
          <div className="flex items-center gap-2">
            <Brain className="w-3 h-3 text-muted-foreground/40 flex-shrink-0" />
            <span
              className={cn(
                'text-[10px] font-semibold rounded-full px-1.5 py-0.5 leading-none',
                thinking_enabled
                  ? 'bg-amber-500/10 text-amber-400 border border-amber-500/25'
                  : 'bg-muted/40 text-muted-foreground/50 border border-border/20'
              )}
            >
              {thinking_enabled ? '✦ Thinking' : 'Standard'}
            </span>
          </div>

          {/* Tools */}
          {resolvedTools.length > 0 && (
            <div className="flex items-start gap-2">
              <Wrench className="w-3 h-3 text-muted-foreground/40 flex-shrink-0 mt-0.5" />
              <div className="flex flex-wrap gap-1">
                {resolvedTools.slice(0, 3).map((t) => (
                  <span
                    key={t}
                    className="text-[9px] font-mono px-1.5 py-0.5 rounded-md text-muted-foreground/60 truncate max-w-[80px]"
                    style={{
                      background: 'hsl(var(--muted)/0.35)',
                      border: '1px solid hsl(var(--border)/0.2)',
                    }}
                    title={t}
                  >
                    {t}
                  </span>
                ))}
                {resolvedTools.length > 3 && (
                  <span className="text-[9px] text-muted-foreground/40 font-mono">
                    +{resolvedTools.length - 3}
                  </span>
                )}
              </div>
            </div>
          )}
        </div>

        {/* ──────────────── ACTIVE PULSE BAR ──────────────── */}
        {isActive && (
          <div className="mt-3 relative overflow-hidden rounded-full h-1 bg-muted/20">
            <div
              className="absolute inset-y-0 left-0 w-1/2 rounded-full"
              style={{
                background: `linear-gradient(90deg, transparent, ${color.base}, transparent)`,
                animation: 'shimmer 1.6s ease-in-out infinite',
              }}
            />
          </div>
        )}

        {/* ──────────────── COMPLETED CHECK STRIP ──────────────── */}
        {isCompleted && (
          <div
            className="mt-3 flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-[10px] font-semibold"
            style={{
              background: `${color.base}0d`,
              border: `1px solid ${color.base}25`,
              color: color.base,
            }}
          >
            <Zap className="w-2.5 h-2.5" />
            <span>Complete</span>
            {duration_ms != null && (
              <span className="ml-auto font-mono opacity-70">{formatDuration(duration_ms)}</span>
            )}
          </div>
        )}

        {/* ──────────────── ERROR STRIP ──────────────── */}
        {isError && (
          <div className="mt-3 flex items-center gap-2 rounded-lg bg-rose-500/10 border border-rose-500/25 px-2.5 py-1.5 text-[10px] font-semibold text-rose-400">
            <AlertCircle className="w-2.5 h-2.5" />
            <span>Execution failed</span>
          </div>
        )}
      </div>

      {/* ──────────────── BOTTOM ACCENT BAR ──────────────── */}
      {!isIdle && (
        <div
          className="absolute bottom-0 left-3 right-3 h-px rounded-full"
          style={{
            background: `linear-gradient(90deg, transparent, ${color.base}${isCompleted ? '40' : '20'}, transparent)`,
          }}
        />
      )}

      {/* Right handle */}
      <Handle
        type="source"
        position={Position.Right}
        className="!transition-all !duration-200"
        style={getHandleStyle(isIdle, isActive, color)}
      />
    </div>
  )
}
