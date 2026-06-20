import type { AgentStatus } from '@/types/events'

export interface AgentColor {
  base: string
  light: string
  border: string
  bg: string
  ring: string
  text: string
  gradient: string
}

const palette: AgentColor[] = [
  {
    base: '#6366f1',
    light: '#818cf8',
    border: 'border-indigo-500/40',
    bg: 'bg-indigo-500/5 dark:bg-indigo-500/10',
    ring: 'ring-indigo-500/30',
    text: 'text-indigo-600 dark:text-indigo-400',
    gradient: 'from-indigo-500/20 to-indigo-600/5',
  },
  {
    base: '#d97706',
    light: '#f59e0b',
    border: 'border-amber-500/40',
    bg: 'bg-amber-500/5 dark:bg-amber-500/10',
    ring: 'ring-amber-500/30',
    text: 'text-amber-700 dark:text-amber-400',
    gradient: 'from-amber-500/20 to-amber-600/5',
  },
  {
    base: '#10b981',
    light: '#34d399',
    border: 'border-emerald-500/40',
    bg: 'bg-emerald-500/5 dark:bg-emerald-500/10',
    ring: 'ring-emerald-500/30',
    text: 'text-emerald-600 dark:text-emerald-400',
    gradient: 'from-emerald-500/20 to-emerald-600/5',
  },
  {
    base: '#db2777',
    light: '#ec4899',
    border: 'border-pink-500/40',
    bg: 'bg-pink-500/5 dark:bg-pink-500/10',
    ring: 'ring-pink-500/30',
    text: 'text-pink-600 dark:text-pink-400',
    gradient: 'from-pink-500/20 to-pink-600/5',
  },
  {
    base: '#0891b2',
    light: '#06b6d4',
    border: 'border-cyan-500/40',
    bg: 'bg-cyan-500/5 dark:bg-cyan-500/10',
    ring: 'ring-cyan-500/30',
    text: 'text-cyan-700 dark:text-cyan-400',
    gradient: 'from-cyan-500/20 to-cyan-600/5',
  },
  {
    base: '#7c3aed',
    light: '#8b5cf6',
    border: 'border-violet-500/40',
    bg: 'bg-violet-500/5 dark:bg-violet-500/10',
    ring: 'ring-violet-500/30',
    text: 'text-violet-600 dark:text-violet-400',
    gradient: 'from-violet-500/20 to-violet-600/5',
  },
]

export function getAgentColor(index: number): AgentColor {
  return palette[index % palette.length]
}

export function getAgentColorByName(name: string, stages: string[]): AgentColor {
  const idx = stages.indexOf(name)
  return getAgentColor(idx >= 0 ? idx : 0)
}

export function getStatusIcon(status: AgentStatus): string {
  switch (status) {
    case 'idle':
      return '○'
    case 'active':
      return '◉'
    case 'completed':
      return '✓'
    case 'error':
      return '✗'
  }
}
