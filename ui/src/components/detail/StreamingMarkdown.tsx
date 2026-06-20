import React, { useMemo, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import rehypeHighlight from 'rehype-highlight'
import rehypeRaw from 'rehype-raw'
import { cn } from '@/lib/utils'
import { Check, Copy, ChevronRight, Lightbulb, CheckCircle2, AlertTriangle } from 'lucide-react'

import 'highlight.js/styles/github-dark.css'

// ── Types ─────────────────────────────────────────────────────────────────────
interface StreamingMarkdownProps {
  text: string
  isStreaming?: boolean
  className?: string
}

type Block = { type: 'think'; content: string } | { type: 'text'; content: string }

// ── Helpers ───────────────────────────────────────────────────────────────────
function parseBlocks(raw: string): Block[] {
  const blocks: Block[] = []
  const regex = /<think>([\s\S]*?)(<\/think>|$)/g
  let last = 0
  let match: RegExpExecArray | null
  while ((match = regex.exec(raw)) !== null) {
    if (match.index > last) {
      const before = raw.slice(last, match.index)
      if (before.trim()) blocks.push({ type: 'text', content: before })
    }
    blocks.push({ type: 'think', content: match[1] })
    last = match.index + match[0].length
  }
  const tail = raw.slice(last)
  if (tail.trim()) blocks.push({ type: 'text', content: tail })
  return blocks
}

// Custom cleaner for React element children to strip trailing '\>' or similar characters if they render literally
function cleanElementText(children: React.ReactNode): React.ReactNode {
  if (typeof children === 'string') {
    return children.replace(/\\>$/, '').trim()
  }
  if (Array.isArray(children)) {
    return children.map((c, i) => {
      if (i === children.length - 1) {
        return cleanElementText(c)
      }
      return c
    })
  }
  return children
}

function extractText(node: React.ReactNode): string {
  if (typeof node === 'string') return node
  if (typeof node === 'number') return String(node)
  if (Array.isArray(node)) return node.map(extractText).join('')
  if (React.isValidElement(node))
    return extractText((node.props as { children?: React.ReactNode }).children)
  return ''
}

function CodeBlockCopyButton({ getText }: { getText: () => string }) {
  const [copied, setCopied] = React.useState(false)

  const handleCopy = useCallback(() => {
    navigator.clipboard.writeText(getText()).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }, [getText])

  return (
    <button
      onClick={handleCopy}
      className={cn(
        'flex items-center gap-1.5 rounded-md px-2 py-1 text-[10px] font-medium transition-all duration-150 select-none border cursor-pointer',
        copied
          ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
          : 'bg-zinc-800/60 hover:bg-zinc-700/80 text-zinc-400 border-zinc-700/60 hover:text-zinc-200 active:scale-95'
      )}
      title="Copy"
    >
      {copied ? (
        <>
          <Check className="w-3 h-3" />
          <span>Copied!</span>
        </>
      ) : (
        <>
          <Copy className="w-3 h-3" />
          <span>Copy</span>
        </>
      )}
    </button>
  )
}

// ── Code block ────────────────────────────────────────────────────────────────
function CodeBlock({ language, children }: { language: string; children: React.ReactNode }) {
  const lang = language || 'plaintext'
  const getText = useCallback(() => extractText(children), [children])

  return (
    <div className="my-4 rounded-lg overflow-hidden text-[12.5px] border border-zinc-200/50 dark:border-zinc-800 bg-zinc-900 shadow-sm">
      {/* toolbar */}
      <div className="flex items-center justify-between px-3.5 py-1.5 border-b border-zinc-800/80 bg-zinc-900/90 text-zinc-400">
        <span className="font-mono text-[10px] font-semibold uppercase tracking-wider">{lang}</span>
        <CodeBlockCopyButton getText={getText} />
      </div>
      {/* body */}
      <pre className="overflow-x-auto m-0 p-4 leading-[1.7] font-mono text-[12px] bg-zinc-950/90 text-zinc-100 shadow-inner">
        {children}
      </pre>
    </div>
  )
}

// ── Think block ───────────────────────────────────────────────────────────────
function ThinkBlock({ content, defaultOpen }: { content: string; defaultOpen: boolean }) {
  const [open, setOpen] = React.useState(defaultOpen)

  return (
    <div className="my-3 rounded-lg overflow-hidden text-xs border border-amber-200 dark:border-amber-500/15 bg-amber-50/40 dark:bg-amber-500/5 shadow-sm">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-2 px-3 py-2.5 text-left transition-colors hover:bg-amber-100/50 dark:hover:bg-amber-500/10 text-amber-700 dark:text-amber-400 select-none cursor-pointer"
      >
        <ChevronRight
          className="w-3.5 h-3.5 shrink-0 transition-transform duration-200"
          style={{ transform: open ? 'rotate(90deg)' : 'rotate(0deg)' }}
        />
        <Lightbulb className="w-3.5 h-3.5 shrink-0 opacity-80" />
        <span className="font-semibold">Thinking Process</span>
        <span className="ml-auto font-normal text-[10px] opacity-60">
          {open ? 'collapse' : 'expand'}
        </span>
      </button>

      {open && (
        <div className="px-4.5 pb-4 pt-2 font-mono leading-relaxed whitespace-pre-wrap text-zinc-600 dark:text-muted-foreground border-t border-amber-200 dark:border-amber-500/10">
          {content}
        </div>
      )}
    </div>
  )
}

// ── Markdown prose ────────────────────────────────────────────────────────────
function Prose({ content, isStreaming }: { content: string; isStreaming?: boolean }) {
  return (
    <div
      className={cn(
        'prose dark:prose-invert prose-sm max-w-none',
        // headings
        '[&_h1]:text-[15px] [&_h1]:font-bold [&_h1]:mt-5 [&_h1]:mb-2.5 [&_h1]:text-foreground [&_h1]:tracking-tight',
        '[&_h2]:text-[13px] [&_h2]:font-bold [&_h2]:mt-4 [&_h2]:mb-2 [&_h2]:text-foreground/90 [&_h2]:tracking-tight',
        '[&_h3]:text-[12px] [&_h3]:font-semibold [&_h3]:mt-3 [&_h3]:mb-1.5 [&_h3]:text-foreground/80',
        // paragraphs
        '[&_p]:leading-[1.75] [&_p]:mb-3 [&_p]:last:mb-0 [&_p]:text-[13px] [&_p]:text-foreground/90',
        // lists
        '[&_ul]:my-2.5 [&_ul]:ml-5 [&_ul]:list-disc [&_ul]:space-y-1.5',
        '[&_ol]:my-2.5 [&_ol]:ml-5 [&_ol]:list-decimal [&_ol]:space-y-1.5',
        '[&_li]:leading-[1.7] [&_li]:text-[13px] [&_li]:text-foreground/90',
        // table
        '[&_table]:w-full [&_table]:text-[12px] [&_table]:my-4 [&_table]:border-collapse [&_table]:rounded-lg [&_table]:overflow-hidden [&_table]:border [&_table]:border-border/30',
        '[&_td]:border-b [&_td]:border-border/20 [&_td]:px-3.5 [&_td]:py-2 [&_td]:text-foreground/85',
        '[&_hr]:border-border/20 [&_hr]:my-4.5',
        '[&_strong]:font-semibold [&_strong]:text-foreground',
        // override prose pre/code so our custom component owns it
        '[&_pre]:!bg-transparent [&_pre]:!p-0 [&_pre]:!m-0 [&_pre]:!border-0 [&_pre]:!shadow-none [&_pre]:!rounded-none',
        '[&_pre>code]:!bg-transparent'
      )}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeHighlight, rehypeRaw]}
        components={{
          // Custom handlers for best-practice and gotcha HTML tags
          'best-practice': ({ children, id }: { children: React.ReactNode; id?: string }) => {
            const cleaned = cleanElementText(children)
            return (
              <div id={id} className="my-4 flex gap-3 p-4 rounded-lg border border-emerald-500/20 bg-emerald-500/5 text-foreground/90 shadow-sm relative overflow-hidden group">
                <div className="absolute top-0 left-0 bottom-0 w-1 bg-emerald-500" />
                <div className="text-emerald-500 shrink-0 mt-0.5">
                  <CheckCircle2 className="w-4.5 h-4.5" />
                </div>
                <div>
                  <div className="font-semibold text-emerald-600 dark:text-emerald-400 text-[10px] uppercase tracking-wider mb-1">Best Practice</div>
                  <div className="text-[13px] leading-relaxed">{cleaned}</div>
                </div>
              </div>
            )
          },

          'gotcha': ({ children, id }: { children: React.ReactNode; id?: string }) => {
            const cleaned = cleanElementText(children)
            return (
              <div id={id} className="my-4 flex gap-3 p-4 rounded-lg border border-amber-500/20 bg-amber-500/5 text-foreground/90 shadow-sm relative overflow-hidden group">
                <div className="absolute top-0 left-0 bottom-0 w-1 bg-amber-500" />
                <div className="text-amber-500 shrink-0 mt-0.5">
                  <AlertTriangle className="w-4.5 h-4.5" />
                </div>
                <div>
                  <div className="font-semibold text-amber-600 dark:text-amber-400 text-[10px] uppercase tracking-wider mb-1">Gotcha</div>
                  <div className="text-[13px] leading-relaxed">{cleaned}</div>
                </div>
              </div>
            )
          },

          code({ className, children, ...props }: any) {
            const isBlock = className?.includes('language-')
            if (!isBlock) {
              return (
                <code
                  className="rounded px-1.5 py-0.5 text-[0.82em] font-mono bg-muted/60 border border-border/30 text-foreground font-semibold"
                  {...props}
                >
                  {children}
                </code>
              )
            }
            return (
              <code
                className={className}
                style={{
                  background: 'transparent',
                  fontSize: 'inherit',
                  display: 'block',
                }}
                {...props}
              >
                {children}
              </code>
            )
          },

          pre({ children }: any) {
            let lang = ''
            React.Children.forEach(children, (child) => {
              if (React.isValidElement(child)) {
                const cls = (child.props as { className?: string }).className ?? ''
                const m = cls.match(/language-(\w+)/)
                if (m) lang = m[1]
              }
            })
            return <CodeBlock language={lang}>{children}</CodeBlock>
          },

          blockquote({ children, ...props }: any) {
            return (
              <blockquote
                className="border-l-3 pl-4 italic my-3 text-[13px] border-primary/50 text-muted-foreground bg-muted/10 py-1 rounded-r-md"
                {...props}
              >
                {children}
              </blockquote>
            )
          },

          a({ children, href, ...props }: any) {
            return (
              <a
                href={href}
                className="underline underline-offset-2 decoration-primary/40 hover:decoration-primary transition-all text-primary"
                target="_blank"
                rel="noreferrer"
                {...props}
              >
                {children}
              </a>
            )
          },

          th({ children, ...props }: any) {
            return (
              <th
                className="px-3.5 py-2 text-left font-semibold text-[11px] uppercase tracking-wider bg-muted/40 border-b border-border/30 text-muted-foreground"
                {...props}
              >
                {children}
              </th>
            )
          },

          td({ children, ...props }: any) {
            return (
              <td className="px-3.5 py-2 text-[12px]" {...props}>
                {children}
              </td>
            )
          },
        } as any}
      >
        {content}
      </ReactMarkdown>

      {/* blinking caret while streaming */}
      {isStreaming && (
        <span
          className="inline-block w-[2px] h-[15px] ml-0.5 align-text-bottom rounded-[1px] bg-primary animate-pulse"
          style={{ animationDuration: '0.8s' }}
        />
      )}
    </div>
  )
}

// ── Public ────────────────────────────────────────────────────────────────────
export function StreamingMarkdown({
  text,
  isStreaming = false,
  className,
}: StreamingMarkdownProps) {
  const cleanedText = useMemo(() => {
    if (!text) return ''
    let filtered = text
      .split('\n')
      .filter((line) => !line.startsWith('[Tool Call] ') && !line.startsWith('[Tool Result] '))
      .join('\n')

    filtered = filtered
      .replace(/""\}\}\}\}/g, '')
      .replace(/<tool_call\|[\s\S]*?(?:>|$)/g, '')
      .replace(/<tool_call[\s\S]*?(?:>|$)/g, '')
      .replace(/<\/tool_call>/g, '')
      .replace(/<tool_call/g, '')
      .replace(/tool_call/g, '')
      .replace(/\|/g, '')
      .replace(/\\>/g, '')

    return filtered
  }, [text])

  const blocks = useMemo(() => parseBlocks(cleanedText), [cleanedText])
  if (!cleanedText) return null

  return (
    <div className={cn('text-sm text-foreground/90', className)}>
      {blocks.map((block, i) => {
        const isLast = i === blocks.length - 1
        if (block.type === 'think') {
          const incomplete = isStreaming && isLast && !cleanedText.includes('</think>')
          return <ThinkBlock key={i} content={block.content} defaultOpen={incomplete} />
        }
        return <Prose key={i} content={block.content} isStreaming={isStreaming && isLast} />
      })}
    </div>
  )
}
