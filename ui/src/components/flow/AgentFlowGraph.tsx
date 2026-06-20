import {
  ReactFlow,
  type Node,
  type Edge,
  Controls,
  Background,
  BackgroundVariant,
  type NodeChange,
  MarkerType,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useState, useMemo, useCallback, useEffect } from 'react'
import type { PipelineRun } from '@/types/events'
import { AgentNode } from './AgentNode'
import { FlowEdge } from './FlowEdge'
import { getAgentColor } from '@/lib/agent-colors'

const nodeTypes = { agent: AgentNode }
const edgeTypes = { flow: FlowEdge }

interface AgentFlowGraphProps {
  run: PipelineRun
  selectedAgent: string | null
  onSelectAgent: (name: string | null) => void
}

export function buildAgentFlowGraph(
  run: PipelineRun,
  selectedAgent: string | null,
  nodePositions: Record<string, { x: number; y: number }>
) {
  const stages = run.pipeline_stages
  const NODE_WIDTH = 280
  const H_GAP = 80
  const V_CENTER = 0

  const nodes: Node[] = stages.map((stage, i) => {
    const defaultPos = {
      x: i * (NODE_WIDTH + H_GAP),
      y: V_CENTER,
    }
    return {
      id: stage,
      type: 'agent',
      position: nodePositions[stage] ?? defaultPos,
      data: {
        ...run.agents[stage],
        name: run.agents[stage]?.name ?? stage,
        runModelName: run.model_name,
        selected: selectedAgent === stage,
        color: getAgentColor(i),
        stageIndex: i,
        totalStages: stages.length,
      },
    }
  })

  const edges: Edge[] = []

  for (let i = 0; i < stages.length - 1; i++) {
    const source = stages[i]
    const target = stages[i + 1]
    const sourceAgent = run.agents[source]
    const targetAgent = run.agents[target]
    const sourceColor = getAgentColor(i)

    const isFlowing = sourceAgent?.status === 'completed' && targetAgent?.status === 'active'
    const isCompleted = sourceAgent?.status === 'completed' && targetAgent?.status === 'completed'
    const sourceIsIdle = !sourceAgent || sourceAgent.status === 'idle'

    edges.push({
      id: `${source}-${target}`,
      source,
      target,
      type: 'flow',
      markerEnd: {
        type: MarkerType.ArrowClosed,
        width: 14,
        height: 14,
        color: sourceAgent?.status === 'completed' ? sourceColor.base : 'hsl(var(--muted-foreground))',
      },
      data: {
          isFlowing,
          isRetry: false,
          sourceColor: sourceIsIdle ? 'hsl(var(--muted-foreground))' : sourceColor.base,
          strokeOpacity: sourceIsIdle ? 0.55 : isCompleted ? 0.9 : 0.75,
        },
      })
  }

  if (stages.includes('critic') && stages.includes('writer')) {
    const criticColor = getAgentColor(stages.indexOf('critic'))
    edges.push({
      id: 'critic-retry',
      source: 'critic',
      target: 'writer',
      type: 'flow',
      sourceHandle: null,
      targetHandle: null,
      data: {
        isFlowing: false,
        isRetry: true,
        sourceColor: criticColor.base,
        strokeOpacity: run.status === 'running' ? 0.7 : 0.35,
      },
    })
  }

  return { nodes, edges }
}

/**
 * AgentFlowGraph
 *
 * Renders the pipeline stages as a directed flow graph.
 * Uses custom AgentNode cards and FlowEdge connectors with
 * animated glow, gradient strokes, and data-flow particles.
 */
export function AgentFlowGraph({ run, selectedAgent, onSelectAgent }: AgentFlowGraphProps) {
  const [nodePositions, setNodePositions] = useState<Record<string, { x: number; y: number }>>({})

  useEffect(() => {
    setNodePositions({})
  }, [run.run_id])

  const onNodesChange = useCallback((changes: NodeChange[]) => {
    changes.forEach((change) => {
      if (change.type === 'position' && change.position && change.id) {
        setNodePositions((prev) => ({ ...prev, [change.id]: change.position! }))
      }
    })
  }, [])

  const { nodes, edges } = useMemo(
    () => buildAgentFlowGraph(run, selectedAgent, nodePositions),
    [run, selectedAgent, nodePositions]
  )

  return (
    <div className="h-full w-full relative" style={{ background: 'hsl(var(--background))' }}>
      <ReactFlow
        key={run.run_id}
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodesChange={onNodesChange}
        onNodeClick={(_, node) => onSelectAgent(node.id)}
        onPaneClick={() => onSelectAgent(null)}
        fitView
        fitViewOptions={{ padding: 0.25, maxZoom: 1.1 }}
        proOptions={{ hideAttribution: true }}
        minZoom={0.3}
        maxZoom={2}
        // Performance
        elevateEdgesOnSelect
        defaultEdgeOptions={{ type: 'flow' }}
      >
        <Controls
          className="!rounded-xl !border-border/40 !shadow-xl !shadow-black/20"
          style={{
            background: 'hsl(var(--card)/0.8)',
            backdropFilter: 'blur(12px)',
            border: '1px solid hsl(var(--border)/0.4)',
          }}
        />

        {/* Subtle dot grid background */}
        <Background
          variant={BackgroundVariant.Dots}
          gap={28}
          size={1.2}
          color="hsl(var(--muted-foreground) / 0.18)"
        />

        {/* Second cross-hair grid for depth */}
        <Background
          id="bg-cross"
          variant={BackgroundVariant.Lines}
          gap={224}
          lineWidth={0.5}
          color="hsl(var(--muted-foreground) / 0.06)"
        />
      </ReactFlow>
    </div>
  )
}
