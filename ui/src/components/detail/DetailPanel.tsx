import { useRef, useEffect, useState, useCallback, type CSSProperties } from 'react'
import type { PipelineRun } from '@/types/events'
import { cn } from '@/lib/utils'
import { getAgentColorByName } from '@/lib/agent-colors'
import { TypingIndicator } from './TypingIndicator'
import { CriticFeedback } from './CriticFeedback'
import { StreamingMarkdown } from './StreamingMarkdown'
import {
  X,
  Terminal,
  Activity,
  BrainCircuit,
  CheckCircle2,
  AlertCircle,
  Copy,
  Check,
  ChevronDown,
  FileText,
  MessageSquareText,
  Wrench,
  Search,
  Globe,
  FolderSearch,
  Database,
  ShieldCheck,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

interface ToolSegment {
  name: string
  args: string
  result?: string
  index: number
}

interface TextSegment {
  type: 'text'
  content: string
}

interface ToolCallSegment {
  type: 'tool'
  tool: ToolSegment
}

type ResponseSegment = TextSegment | ToolCallSegment

const TOOL_META: Record<string, { label: string; Icon: LucideIcon }> = {
  web_search: { label: 'Web Search', Icon: Search },
  fetch_url: { label: 'Fetch Page', Icon: Globe },
  fetch_url_batch: { label: 'Fetch Pages', Icon: Globe },
  fetch_url_page: { label: 'Fetch Page', Icon: Globe },
  extract_structured_data: { label: 'Extract Data', Icon: FileText },
  grep_code: { label: 'Search Code', Icon: FolderSearch },
  glob_files: { label: 'Find Files', Icon: FolderSearch },
  list_dir_tree: { label: 'List Directory', Icon: FolderSearch },
  view_file_content: { label: 'Read File', Icon: FileText },
  save_memory: { label: 'Save Memory', Icon: Database },
  recall_memory: { label: 'Recall Memory', Icon: Database },
  verify_knowledge_base_json: { label: 'Validate KB', Icon: ShieldCheck },
  check_section_depth: { label: 'Check Section', Icon: ShieldCheck },
  check_feature_depth: { label: 'Check Feature', Icon: ShieldCheck },
  compare_knowledge_bases: { label: 'Compare KB', Icon: ShieldCheck },
  list_tools: { label: 'List Tools', Icon: Wrench },
  load_skill: { label: 'Load Skill', Icon: Wrench },
}

function getToolMeta(name: string): { label: string; Icon: LucideIcon } {
  return TOOL_META[name] ?? { label: name, Icon: Wrench }
}

function summarizeArgs(args: string): string {
  if (!args) return ''
  const cleaned = args
    .replace(/^[{(]+|[})]+$/g, '')
    .replace(/['"]/g, '')
    .trim()
  return cleaned.length > 90 ? `${cleaned.slice(0, 90)}…` : cleaned
}

function InlineToolCall({ tool }: { tool: ToolSegment }) {
  const { label, Icon } = getToolMeta(tool.name)
  const [open, setOpen] = useState(false)
  const running = !tool.result
  const summary = summarizeArgs(tool.args)

  return (
    <div className="overflow-hidden rounded-xl border border-blue-500/20 bg-blue-500/[0.06]">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-2.5 p-2.5 text-left transition-colors hover:bg-blue-500/10"
      >
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-blue-500/25 bg-background text-blue-600 dark:text-blue-400">
          <Icon className="h-3.5 w-3.5" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-bold text-foreground">{label}</span>
            <span className="font-mono text-[9px] text-muted-foreground/60">{tool.name}</span>
            {running ? (
              <span className="inline-flex items-center gap-1 text-[9px] font-semibold uppercase tracking-wide text-blue-600 dark:text-blue-400">
                <span className="h-2.5 w-2.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
                running
              </span>
            ) : (
              <CheckCircle2 className="h-3 w-3 text-emerald-500" />
            )}
          </div>
          {summary && (
            <div className="truncate font-mono text-[10px] text-muted-foreground">{summary}</div>
          )}
        </div>
        <ChevronDown
          className={cn(
            'h-3.5 w-3.5 shrink-0 text-muted-foreground transition-transform',
            open && 'rotate-180'
          )}
        />
      </button>
      {open && (
        <div className="space-y-2 border-t border-blue-500/10 bg-background/50 p-2.5">
          <div>
            <div className="mb-1 text-[9px] font-bold uppercase tracking-wider text-muted-foreground">
              Arguments
            </div>
            <pre className="max-h-32 overflow-auto whitespace-pre-wrap break-words rounded-md border border-border/30 bg-muted/30 p-2 text-[10px] text-foreground/85">
              {tool.args || '{}'}
            </pre>
          </div>
          <div>
            <div className="mb-1 text-[9px] font-bold uppercase tracking-wider text-muted-foreground">
              Result
            </div>
            {tool.result ? (
              <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words rounded-md border border-border/30 bg-muted/40 p-2 text-[10px] text-muted-foreground">
                {tool.result}
              </pre>
            ) : (
              <div className="text-[10px] italic text-muted-foreground">Waiting for result…</div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

interface DetailPanelProps {
  run: PipelineRun
  agentName: string
  onClose: () => void
  width?: number
}

function CopyButton({ text, label = 'Copy' }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = useCallback(() => {
    if (!text) return
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }, [text])

  return (
    <button
      onClick={handleCopy}
      disabled={!text}
      className={cn(
        'flex items-center gap-1 px-2 py-1 text-[10px] font-medium rounded transition-all select-none border',
        copied
          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
          : 'bg-muted/40 hover:bg-muted text-muted-foreground border-border/30 hover:text-foreground active:scale-95'
      )}
      title="Copy to clipboard"
    >
      {copied ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
      <span>{copied ? 'Copied!' : label}</span>
    </button>
  )
}

function cleanLeakedToolSyntax(text: string): string {
  if (!text) return ''
  return text
    .replace(/""\}\}\}\}/g, '')
    .replace(/<tool_call\|[\s\S]*?(?:>|$)/g, '')
    .replace(/<tool_call[\s\S]*?(?:>|$)/g, '')
    .replace(/<\/tool_call>/g, '')
    .replace(/<tool_call/g, '')
    .replace(/tool_call/g, '')
    .replace(/\|/g, '')
}

export function DetailPanel({ run, agentName, onClose, width = 420 }: DetailPanelProps) {
  const agent = run.agents[agentName]
  const responseRef = useRef<HTMLDivElement>(null)
  const color = getAgentColorByName(agentName, run.pipeline_stages)
  const [activeView, setActiveView] = useState<'response' | 'tools' | 'thinking'>('response')

  useEffect(() => {
    if (responseRef.current) {
      responseRef.current.scrollTop = responseRef.current.scrollHeight
    }
  }, [agent?.thinking])

  if (!agent) return null

  const isCritic = agent.name.toLowerCase().includes('critic')
  const isActive = agent.status === 'active'

  const responseSegments: ResponseSegment[] = []
  const toolSegments: ToolSegment[] = []
  const thinkingBuffer: string[] = []
  let currentTextBuffer: string[] = []

  const flushTextBuffer = () => {
    const content = cleanLeakedToolSyntax(currentTextBuffer.join('')).trim()
    if (content.length > 0) {
      responseSegments.push({
        type: 'text',
        content,
      })
    }
    currentTextBuffer = []
  }

  let inThink = false

  agent.thinking.forEach((item, index) => {
    const trimmed = item.trim()
    if (trimmed.startsWith('[Tool Call] ')) {
      flushTextBuffer()
      const callStr = trimmed.slice(12)
      const parenIndex = callStr.indexOf('(')
      const name = parenIndex !== -1 ? callStr.slice(0, parenIndex) : callStr
      const args = parenIndex !== -1 ? callStr.slice(parenIndex + 1, callStr.length - 1) : ''
      const tool: ToolSegment = {
        name,
        args,
        index,
      }
      toolSegments.push(tool)
      responseSegments.push({
        type: 'tool',
        tool,
      })
    } else if (trimmed.startsWith('[Tool Result] ')) {
      flushTextBuffer()
      const resultStr = trimmed.slice(14)
      for (let i = toolSegments.length - 1; i >= 0; i--) {
        if (!toolSegments[i].result) {
          toolSegments[i].result = resultStr
          return
        }
      }
      if (toolSegments.length > 0) {
        toolSegments[toolSegments.length - 1].result = resultStr
      }
    } else {
      let currentItem = item
      while (currentItem.length > 0) {
        if (!inThink) {
          const thinkStart = currentItem.indexOf('<think>')
          if (thinkStart !== -1) {
            const before = currentItem.slice(0, thinkStart)
            if (before) {
              currentTextBuffer.push(before)
            }
            inThink = true
            currentItem = currentItem.slice(thinkStart + 7)
          } else {
            currentTextBuffer.push(currentItem)
            break
          }
        } else {
          const thinkEnd = currentItem.indexOf('</think>')
          if (thinkEnd !== -1) {
            const inside = currentItem.slice(0, thinkEnd)
            if (inside) {
              thinkingBuffer.push(inside)
            }
            inThink = false
            currentItem = currentItem.slice(thinkEnd + 8)
          } else {
            thinkingBuffer.push(currentItem)
            break
          }
        }
      }
    }
  })
  flushTextBuffer()

  const responseText = responseSegments
    .filter((segment): segment is TextSegment => segment.type === 'text')
    .map((segment) => segment.content)
    .join('\n\n')
  const parsedResponse = cleanLeakedToolSyntax(responseText)
  const hasInlineResponseSegments = responseSegments.length > 0
  const parsedThinking = thinkingBuffer.join('').trim()

  const hasTools = toolSegments.length > 0
  const hasResponse = Boolean(parsedResponse.trim())
  const hasThinking = Boolean(parsedThinking.trim())
  const hasStreamContent = isActive || hasResponse || hasTools || hasThinking

  const streamViews = [
    {
      id: 'response' as const,
      label: 'Response',
      icon: MessageSquareText,
      count: responseSegments.length,
      enabled: isActive || hasResponse || hasTools,
    },
    {
      id: 'tools' as const,
      label: 'Tools',
      icon: Wrench,
      count: toolSegments.length,
      enabled: hasTools || agent.tools?.length,
    },
    {
      id: 'thinking' as const,
      label: 'Thinking',
      icon: BrainCircuit,
      count: hasThinking ? 1 : 0,
      enabled: isActive || hasThinking,
    },
  ]
  const visibleView = activeView

  return (
    <div
      className="shrink-0 animate-in slide-in-from-right duration-300 bg-card/75 backdrop-blur-xl flex w-full flex-col border-l border-border/25 shadow-2xl relative z-20 lg:w-[var(--detail-panel-width)]"
      style={
        {
          '--detail-panel-width': `${width}px`,
          height: '100%',
        } as CSSProperties
      }
    >
      {/* Header with agent color accent */}
      <div className="shrink-0 relative overflow-hidden bg-muted/10">
        <div
          className="absolute inset-0 opacity-[0.04]"
          style={{ background: `linear-gradient(135deg, ${color.base}, transparent)` }}
        />
        <div className="relative flex items-center justify-between p-4.5">
          <div className="flex items-center gap-3">
            <div
              className="w-8.5 h-8.5 rounded-lg flex items-center justify-center text-xs font-extrabold shadow-sm font-mono"
              style={{
                background: `${color.base}15`,
                color: color.base,
                border: `1px solid ${color.base}25`,
              }}
            >
              {agent.name.charAt(0).toUpperCase()}
            </div>
            <div>
              <h3 className="font-bold capitalize text-sm tracking-tight text-foreground">
                {agent.name}
              </h3>
              <div className="flex items-center gap-2">
                <span
                  className={cn(
                    'text-[9px] font-extrabold uppercase tracking-widest font-mono',
                    agent.status === 'active' && color.text,
                    agent.status === 'completed' && 'text-emerald-600 dark:text-emerald-400',
                    agent.status === 'error' && 'text-rose-600 dark:text-red-400',
                    agent.status === 'idle' && 'text-muted-foreground/50'
                  )}
                >
                  {agent.status}
                </span>
                {agent.duration_ms != null && (
                  <span className="text-[9px] text-muted-foreground/60 font-medium font-mono">
                    · {(agent.duration_ms / 1000).toFixed(1)}s
                  </span>
                )}
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-muted-foreground hover:bg-muted/60 hover:text-foreground transition-all duration-200 active:scale-95 border border-transparent hover:border-border/35"
          >
            <X className="w-4.5 h-4.5" />
          </button>
        </div>
        <div
          className="h-px w-full"
          style={{ background: `linear-gradient(to right, ${color.base}30, transparent)` }}
        />
      </div>

      {/* Scrollable body */}
      <div className="flex-1 overflow-auto p-4.5 space-y-5 custom-scrollbar">
        {/* Prompt */}
        {agent.prompt_text && (
          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <Terminal className="w-3.5 h-3.5 text-muted-foreground/70" />
                <h4 className="text-[9px] font-bold uppercase tracking-wider text-muted-foreground/80 font-mono">
                  Prompt
                </h4>
              </div>
              <CopyButton text={agent.prompt_text} label="Copy Prompt" />
            </div>
            <pre className="rounded-xl bg-muted/30 dark:bg-black/30 border border-border/40 p-3.5 text-[10.5px] leading-relaxed font-mono whitespace-pre-wrap break-words text-foreground/85 shadow-inner max-h-[160px] overflow-y-auto">
              {agent.prompt_text}
            </pre>
          </section>
        )}

        {/* Live AI stream views */}
        {hasStreamContent && (
          <section className="flex flex-col gap-3">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Activity className="w-3.5 h-3.5 text-muted-foreground/75" />
                <h4 className="text-[9px] font-bold uppercase tracking-wider text-muted-foreground/80 font-mono">
                  Stream
                </h4>
                {isActive && <TypingIndicator />}
              </div>
              {visibleView === 'response' && parsedResponse && (
                <CopyButton text={parsedResponse} label="Copy Response" />
              )}
              {visibleView === 'thinking' && parsedThinking && (
                <CopyButton text={parsedThinking} label="Copy Thinking" />
              )}
            </div>

            <div className="grid grid-cols-3 gap-1 rounded-xl border border-border/30 bg-muted/25 p-1">
              {streamViews.map((view) => {
                const Icon = view.icon
                const selected = visibleView === view.id
                return (
                  <button
                    key={view.id}
                    type="button"
                    onClick={() => setActiveView(view.id)}
                    disabled={!view.enabled}
                    className={cn(
                      'flex min-w-0 items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-[11px] font-semibold transition-colors',
                      selected
                        ? 'bg-background text-foreground shadow-sm'
                        : 'text-muted-foreground hover:bg-background/60 hover:text-foreground',
                      !view.enabled && 'cursor-not-allowed opacity-45 hover:bg-transparent'
                    )}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{view.label}</span>
                    {view.count > 0 && (
                      <span className="rounded bg-muted px-1 text-[9px] tabular-nums text-muted-foreground">
                        {view.count}
                      </span>
                    )}
                  </button>
                )
              })}
            </div>

            <div
              ref={responseRef}
              className={cn(
                'min-h-[140px] rounded-xl border p-4 shadow-sm transition-all duration-300',
                isActive ? 'shadow-md' : 'border-border/25 bg-muted/20 dark:bg-black/20'
              )}
              style={{
                borderColor: isActive ? `${color.base}45` : undefined,
                background: isActive
                  ? `linear-gradient(180deg, ${color.base}04, ${color.base}0c)`
                  : undefined,
                boxShadow: isActive ? `0 4px 24px -4px ${color.base}12` : undefined,
              }}
            >
              {visibleView === 'response' && (
                <>
                  {hasInlineResponseSegments ? (
                    <div className="space-y-3">
                      {responseSegments.map((segment, idx) =>
                        segment.type === 'tool' ? (
                          <InlineToolCall
                            key={`tool-${segment.tool.name}-${segment.tool.index}-${idx}`}
                            tool={segment.tool}
                          />
                        ) : (
                          <StreamingMarkdown
                            key={`text-${idx}`}
                            text={segment.content}
                            isStreaming={isActive && idx === responseSegments.length - 1}
                          />
                        )
                      )}
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 py-4 text-xs italic text-muted-foreground/70">
                      <div className="h-4 w-4 animate-spin rounded-full border-2 border-muted-foreground/45 border-t-transparent" />
                      <span>
                        {isActive ? 'Waiting for response…' : 'No response text captured.'}
                      </span>
                    </div>
                  )}
                </>
              )}

              {visibleView === 'tools' && (
                <div className="space-y-3">
                  {toolSegments.length > 0 ? (
                    toolSegments.map((tool, idx) => (
                      <details
                        key={`${tool.name}-${tool.index}-${idx}`}
                        open={idx === toolSegments.length - 1 || !tool.result}
                        className="group overflow-hidden rounded-xl border border-blue-500/20 bg-blue-500/5"
                      >
                        <summary className="flex cursor-pointer select-none items-center justify-between gap-3 p-3 transition-colors hover:bg-blue-500/10">
                          <div className="flex min-w-0 items-center gap-2">
                            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-blue-500/20 bg-background text-blue-700 dark:text-blue-400">
                              <Wrench className="h-3.5 w-3.5" />
                            </span>
                            <div className="min-w-0">
                              <div className="truncate font-mono text-xs font-bold text-foreground">
                                {tool.name}
                              </div>
                              <div className="text-[10px] text-muted-foreground">
                                Tool call #{idx + 1}
                              </div>
                            </div>
                          </div>
                          <div className="flex shrink-0 items-center gap-2">
                            {tool.result ? (
                              <span className="rounded border border-emerald-500/20 bg-emerald-500/10 px-1.5 py-0.5 text-[9px] font-bold uppercase text-emerald-700 dark:text-emerald-400">
                                Complete
                              </span>
                            ) : (
                              <span className="rounded border border-blue-500/20 bg-blue-500/10 px-1.5 py-0.5 text-[9px] font-bold uppercase text-blue-700 dark:text-blue-400">
                                Running
                              </span>
                            )}
                            <ChevronDown className="h-3.5 w-3.5 text-muted-foreground transition-transform group-open:rotate-180" />
                          </div>
                        </summary>

                        <div className="space-y-3 border-t border-blue-500/10 bg-background/45 p-3">
                          <div className="space-y-1.5">
                            <div className="flex items-center justify-between">
                              <span className="text-[9px] font-bold uppercase tracking-wider text-muted-foreground">
                                Arguments
                              </span>
                              <CopyButton text={tool.args} label="Copy Args" />
                            </div>
                            <pre className="max-h-36 overflow-auto rounded-lg border border-border/30 bg-muted/30 p-2.5 text-[10px] leading-normal text-foreground/85 whitespace-pre-wrap">
                              {tool.args || '{}'}
                            </pre>
                          </div>

                          <div className="space-y-1.5">
                            <div className="flex items-center justify-between">
                              <span className="text-[9px] font-bold uppercase tracking-wider text-muted-foreground">
                                Result
                              </span>
                              {tool.result && <CopyButton text={tool.result} label="Copy Result" />}
                            </div>
                            {tool.result ? (
                              <pre className="max-h-44 overflow-auto rounded-lg border border-border/30 bg-muted/40 p-2.5 text-[10px] leading-normal text-muted-foreground whitespace-pre-wrap">
                                {tool.result}
                              </pre>
                            ) : (
                              <div className="flex items-center gap-2 rounded-lg border border-border/30 bg-muted/25 p-3 text-xs text-muted-foreground">
                                <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
                                Waiting for tool result…
                              </div>
                            )}
                          </div>
                        </div>
                      </details>
                    ))
                  ) : (
                    <div className="rounded-lg border border-border/30 bg-muted/20 p-4">
                      <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                        <Wrench className="h-4 w-4 text-muted-foreground" />
                        No tool activity yet
                      </div>
                      {agent.tools && agent.tools.length > 0 ? (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {agent.tools.map((tool) => (
                            <span
                              key={tool}
                              className="rounded-md border border-border/30 bg-background px-2 py-1 font-mono text-[10px] text-muted-foreground"
                            >
                              {tool}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <p className="mt-1 text-xs text-muted-foreground">
                          This agent has no tools configured.
                        </p>
                      )}
                    </div>
                  )}
                </div>
              )}

              {visibleView === 'thinking' && (
                <div className="space-y-3">
                  <div className="rounded-lg border border-primary/20 bg-primary/5 p-3 text-xs text-muted-foreground">
                    <div className="flex items-center gap-2 font-semibold text-primary/80">
                      <BrainCircuit className="h-4 w-4" />
                      Parsed Thinking Process
                    </div>
                    <p className="mt-1">
                      This view displays the thinking and reasoning process extracted from the
                      model's stream.
                    </p>
                  </div>

                  {parsedThinking ? (
                    <pre className="max-h-[500px] overflow-auto whitespace-pre-wrap break-words rounded-lg border border-border/30 bg-muted/25 p-3.5 text-[10.5px] leading-relaxed text-foreground/80 font-mono shadow-inner">
                      {parsedThinking}
                    </pre>
                  ) : (
                    <div className="flex items-center gap-2 rounded-lg border border-border/30 bg-muted/20 p-4 text-xs text-muted-foreground">
                      <FileText className="h-4 w-4" />
                      {isActive ? 'Waiting for thinking process…' : 'No thoughts captured.'}
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>
        )}

        {/* Critic structured feedback */}
        {isCritic && agent.status === 'completed' && <CriticFeedback agent={agent} />}

        {/* Final output summary (non-critic agents) */}
        {agent.output_summary && !isCritic && agent.status === 'completed' && (
          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                <h4 className="text-[9px] font-bold uppercase tracking-wider text-muted-foreground/80 font-mono">
                  Output
                </h4>
              </div>
              <CopyButton text={agent.output_summary} label="Copy Output" />
            </div>
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4 shadow-sm">
              <pre className="text-xs whitespace-pre-wrap text-emerald-700 dark:text-emerald-400/90 font-mono leading-relaxed break-words shadow-inner">
                {agent.output_summary}
              </pre>
            </div>
          </section>
        )}

        {/* Error */}
        {agent.error && (
          <section className="space-y-2">
            <div className="flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 text-rose-600 dark:text-red-400" />
              <h4 className="text-[9px] font-bold uppercase tracking-wider text-rose-600 dark:text-red-400 font-mono">
                Error
              </h4>
            </div>
            <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 shadow-sm animate-pulse">
              <pre className="text-xs text-rose-600 dark:text-red-400 whitespace-pre-wrap font-mono leading-relaxed break-words shadow-inner">
                {agent.error}
              </pre>
            </div>
          </section>
        )}
      </div>
    </div>
  )
}
