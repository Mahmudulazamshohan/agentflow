import { BaseEdge, EdgeLabelRenderer, getBezierPath, type EdgeProps } from '@xyflow/react'

interface FlowEdgeData {
  isFlowing?: boolean
  isRetry?: boolean
  sourceColor?: string
  strokeOpacity?: number
}

/**
 * FlowEdge — Custom animated edge for the Agentflow pipeline graph.
 *
 * States:
 *  - idle:      thin dashed grey line
 *  - flowing:   thick glowing line with animated gradient pulse
 *  - retry:     red dashed arc with "retry" label
 *  - completed: solid colored line with soft glow
 */
export function FlowEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
  markerEnd,
  style,
}: EdgeProps) {
  const edgeData = (data ?? {}) as FlowEdgeData
  const { isFlowing, isRetry, sourceColor, strokeOpacity = 1 } = edgeData

  const [edgePath, labelX, labelY] = getBezierPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
  })

  const edgeId = `edge-gradient-${id}`
  const glowId = `edge-glow-${id}`

  // Derive display props
  const strokeColor = isRetry
    ? '#ef4444'
    : isFlowing
      ? (sourceColor ?? '#6366f1')
      : (sourceColor ?? 'hsl(var(--border))')

  const strokeWidth = isFlowing ? 2.5 : isRetry ? 1.5 : 2
  const strokeDasharray = isRetry ? '6 4' : undefined

  return (
    <>
      <defs>
        {/* Gradient for active flowing edges */}
        {isFlowing && (
          <linearGradient
            id={edgeId}
            x1="0%"
            y1="0%"
            x2="100%"
            y2="0%"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stopColor={strokeColor} stopOpacity="0.3" />
            <stop offset="50%" stopColor={strokeColor} stopOpacity="1" />
            <stop offset="100%" stopColor={strokeColor} stopOpacity="0.6" />
          </linearGradient>
        )}
        {/* Glow filter */}
        {(isFlowing || isRetry) && (
          <filter id={glowId} x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation={isFlowing ? '2.5' : '1.5'} result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        )}
      </defs>

      {/* Shadow/glow layer */}
      {(isFlowing || isRetry) && (
        <BaseEdge
          id={`${id}-glow`}
          path={edgePath}
          style={{
            stroke: strokeColor,
            strokeWidth: strokeWidth + 3,
            strokeOpacity: 0.15,
            filter: `url(#${glowId})`,
            strokeDasharray,
            fill: 'none',
          }}
        />
      )}

      {/* Main edge */}
      <BaseEdge
        id={id}
        path={edgePath}
        markerEnd={markerEnd}
        style={{
          ...style,
          stroke: isFlowing ? `url(#${edgeId})` : strokeColor,
          strokeWidth,
          strokeOpacity,
          strokeDasharray,
          filter: isFlowing ? `url(#${glowId})` : undefined,
          fill: 'none',
          transition: 'stroke 0.4s ease, stroke-opacity 0.4s ease',
        }}
      />

      {/* Animated data-flow particle on active edges */}
      {isFlowing && (
        <circle r="4" fill={strokeColor} opacity="0.9">
          <animateMotion
            dur="1.8s"
            repeatCount="indefinite"
            path={edgePath}
            calcMode="spline"
            keySplines="0.4 0 0.6 1"
          />
          <animate attributeName="opacity" values="0;1;1;0" dur="1.8s" repeatCount="indefinite" />
        </circle>
      )}

      {/* Retry label */}
      {isRetry && (
        <EdgeLabelRenderer>
          <div
            style={{
              position: 'absolute',
              transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
              pointerEvents: 'all',
            }}
            className="nodrag nopan"
          >
            <span className="rounded-full border border-red-500/30 bg-red-500/10 px-2 py-0.5 text-[8px] font-bold uppercase tracking-widest text-red-400 backdrop-blur-sm shadow-sm">
              retry
            </span>
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}
