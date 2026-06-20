import { describe, it, expect, vi } from 'vitest'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ThemeProvider } from '@/store/theme-context'
import { RunCard } from '@/components/dashboard/RunCard'
import { RunCardSkeleton } from '@/components/dashboard/RunCardSkeleton'
import { DetailPanel } from '@/components/detail/DetailPanel'
import { buildAgentFlowGraph } from '@/components/flow/AgentFlowGraph'
import type { PipelineRun } from '@/types/events'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
    },
  },
})

function renderWithClient(ui: React.ReactElement) {
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>{ui}</ThemeProvider>
    </QueryClientProvider>
  )
}

const mockRun: PipelineRun = {
  run_id: 'test-1',
  topic: 'Python asyncio',
  model_name: 'qwen3:27b',
  status: 'running',
  pipeline_stages: ['researcher', 'synthesizer', 'critic', 'writer'],
  agents: {
    researcher: { name: 'researcher', status: 'active', thinking: [] },
    synthesizer: { name: 'synthesizer', status: 'idle', thinking: [] },
    critic: { name: 'critic', status: 'idle', thinking: [] },
    writer: { name: 'writer', status: 'idle', thinking: [] },
  },
  startTime: '2024-01-01T00:00:00Z',
}

describe('RunCard', () => {
  it('renders topic and model name', () => {
    renderWithClient(<RunCard run={mockRun} onClick={() => {}} />)
    expect(screen.getByText('Python asyncio')).toBeInTheDocument()
    expect(screen.getByText(/qwen3:27b/)).toBeInTheDocument()
  })

  it('shows time ago for creation time', () => {
    renderWithClient(<RunCard run={mockRun} onClick={() => {}} />)
    // Should show relative time (e.g., "1 year ago" since mock date is 2024-01-01)
    expect(screen.getByText(/ago|just now/)).toBeInTheDocument()
  })

  it('shows Running badge for running status', () => {
    renderWithClient(<RunCard run={mockRun} onClick={() => {}} />)
    expect(screen.getByText('Running')).toBeInTheDocument()
  })

  it('shows active agent name', () => {
    renderWithClient(<RunCard run={mockRun} onClick={() => {}} />)
    expect(screen.getByText(/researcher agent working/i)).toBeInTheDocument()
  })

  it('shows duration when available', () => {
    const completed: PipelineRun = { ...mockRun, status: 'completed', total_duration_ms: 12500 }
    renderWithClient(<RunCard run={completed} onClick={() => {}} />)
    expect(screen.getByText('12.5s')).toBeInTheDocument()
  })
})

describe('RunCardSkeleton', () => {
  it('renders without errors', () => {
    const { container } = renderWithClient(<RunCardSkeleton />)
    expect(container.querySelector('.animate-pulse')).toBeInTheDocument()
  })
})

describe('DetailPanel', () => {
  it('separates response text from tool activity', () => {
    const mockRun: PipelineRun = {
      run_id: 'test-1',
      topic: 'Python asyncio',
      model_name: 'qwen3:27b',
      status: 'running',
      pipeline_stages: ['researcher'],
      agents: {
        researcher: {
          name: 'researcher',
          status: 'active',
          thinking: [
            'Before calling the tool.',
            "[Tool Call] web_search({'query': 'asyncio'})",
            '[Tool Result] web search result snippet',
            'After calling the tool.',
          ],
        },
      },
      startTime: '2024-01-01T00:00:00Z',
    }

    render(<DetailPanel run={mockRun} agentName="researcher" onClose={() => {}} />)

    // Should render the text segments
    expect(screen.getByText('Before calling the tool.')).toBeInTheDocument()
    expect(screen.getByText('After calling the tool.')).toBeInTheDocument()
    expect(screen.getByText('Web Search')).toBeInTheDocument()
    expect(screen.getByText('web_search')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /tools/i }))

    // Should render the tool call in the Tools view
    expect(screen.getByText('web_search')).toBeInTheDocument()
    expect(screen.getByText("{'query': 'asyncio'}")).toBeInTheDocument()
    expect(screen.getByText('web search result snippet')).toBeInTheDocument()
  })

  it('separates thinking blocks from response text', () => {
    const mockRun: PipelineRun = {
      run_id: 'test-1',
      topic: 'Python asyncio',
      model_name: 'qwen3:27b',
      status: 'running',
      pipeline_stages: ['researcher'],
      agents: {
        researcher: {
          name: 'researcher',
          status: 'active',
          thinking: [
            '<think>',
            'Analyzing asyncio concepts...',
            '</think>',
            'This is the actual final response content.',
          ],
        },
      },
      startTime: '2024-01-01T00:00:00Z',
    }

    render(<DetailPanel run={mockRun} agentName="researcher" onClose={() => {}} />)

    // Response tab should render the response content but NOT the thinking process
    expect(screen.getByText('This is the actual final response content.')).toBeInTheDocument()
    expect(screen.queryByText('Analyzing asyncio concepts...')).not.toBeInTheDocument()

    // Switch to Thinking tab
    fireEvent.click(screen.getByRole('button', { name: /thinking/i }))

    // Thinking view should render the parsed thinking process
    expect(screen.getByText('Analyzing asyncio concepts...')).toBeInTheDocument()
    expect(screen.queryByText('This is the actual final response content.')).not.toBeInTheDocument()
  })
})

describe('AgentFlowGraph', () => {
  it('keeps pipeline edges visible after a run starts updating agent state', () => {
    const idleRun: PipelineRun = {
      run_id: 'graph-run',
      topic: 'Graph test',
      model_name: 'qwen3:27b',
      status: 'running',
      pipeline_stages: ['researcher', 'writer', 'critic'],
      agents: {
        researcher: { name: 'researcher', status: 'idle', thinking: [] },
        writer: { name: 'writer', status: 'idle', thinking: [] },
        critic: { name: 'critic', status: 'idle', thinking: [] },
      },
      startTime: '2024-01-01T00:00:00Z',
    }

    const activeRun: PipelineRun = {
      ...idleRun,
      agents: {
        ...idleRun.agents,
        researcher: {
          ...idleRun.agents.researcher,
          status: 'active',
          startTime: '2024-01-01T00:00:05Z',
        },
      },
    }

    const idleGraph = buildAgentFlowGraph(idleRun, null, {})
    const activeGraph = buildAgentFlowGraph(activeRun, null, {})

    expect(idleGraph.edges).toHaveLength(3)
    expect(activeGraph.edges).toHaveLength(3)
    expect(activeGraph.edges.map((edge) => edge.id)).toEqual(idleGraph.edges.map((edge) => edge.id))
  })
})

const CrashingComponent = () => {
  throw new Error('Render failure')
}

describe('ErrorBoundary', () => {
  it('catches render errors and displays fallback UI', () => {
    // Suppress console.error in tests to keep output clean
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

    render(
      <ErrorBoundary>
        <CrashingComponent />
      </ErrorBoundary>
    )

    expect(screen.getByText('Something went wrong')).toBeInTheDocument()
    expect(screen.getByText(/Render failure/)).toBeInTheDocument()

    consoleSpy.mockRestore()
  })
})
