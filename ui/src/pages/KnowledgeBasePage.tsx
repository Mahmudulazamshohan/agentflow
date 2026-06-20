import { useState, useMemo } from 'react'
import {
  BookOpen,
  FileText,
  ChevronRight,
  ChevronDown,
  Cpu,
  Calendar,
  ExternalLink,
  CornerDownRight,
  Terminal,
  Lightbulb,
  ShieldAlert,
  FileCode,
  Tag,
  Boxes,
  Compass,
  Clock,
  HardDrive,
  BookMarked
} from 'lucide-react'
import { useKBFilesQuery, useKBFileContentQuery } from '@/hooks/use-api'
import { StreamingMarkdown } from '@/components/detail/StreamingMarkdown'

interface ParsedMetadata {
  title?: string
  topic?: string
  generated_at?: string
  model?: string
  swarm_version?: string
  keyConcepts?: string[]
  dependencies?: string[]
  coreUtils?: string[]
}

function parseMarkdown(rawContent: string) {
  let markdown = rawContent
  let metadata: ParsedMetadata = {}

  if (!markdown) return { content: '', metadata }

  // Parse YAML Frontmatter
  const yamlMatch = markdown.match(/^---\r?\n([\s\S]*?)\r?\n---/)
  if (yamlMatch) {
    const yamlText = yamlMatch[1]
    markdown = markdown.slice(yamlMatch[0].length).trim()
    yamlText.split('\n').forEach((line) => {
      const parts = line.split(':')
      if (parts.length >= 2) {
        const key = parts[0].trim()
        const value = parts
          .slice(1)
          .join(':')
          .trim()
          .replace(/^['"]|['"]$/g, '')
        if (key === 'keyConcepts' || key === 'dependencies' || key === 'coreUtils') {
          (metadata as any)[key] = value.split(',').map((s) => s.trim()).filter(Boolean)
        } else {
          (metadata as any)[key] = value
        }
      }
    })
  }

  // Parse JSON/XML Metadata
  const metadataTagMatch = markdown.match(/<metadata>([\s\S]*?)<\/metadata>/)
  if (metadataTagMatch) {
    markdown = markdown.replace(/<metadata>[\s\S]*?<\/metadata>/g, '').trim()
    try {
      const parsedJSON = JSON.parse(metadataTagMatch[1].trim())
      metadata = {
        ...metadata,
        keyConcepts: parsedJSON.keyConcepts || metadata.keyConcepts,
        dependencies: parsedJSON.dependencies || metadata.dependencies,
        coreUtils: parsedJSON.coreUtils || metadata.coreUtils,
        title: parsedJSON.headline || metadata.title,
        topic: parsedJSON.subject || metadata.topic,
      }
    } catch (e) {
      console.warn('Failed to parse JSON metadata', e)
    }
  }

  return { content: markdown, metadata }
}

const TAB_META = {
  'index.md': { label: 'Overview', icon: BookOpen },
  'api.md': { label: 'API Reference', icon: Terminal },
  'examples.md': { label: 'Examples', icon: FileCode },
  'best-practices.md': { label: 'Best Practices', icon: ShieldAlert },
}

export function KnowledgeBasePage() {
  const [selectedFile, setSelectedFile] = useState<string | null>(null)
  const [selectedFeature, setSelectedFeature] = useState<string | null>(null)
  const [selectedTab, setSelectedTab] = useState<string>('index.md')
  const [expandedFiles, setExpandedFiles] = useState<Record<string, boolean>>({})

  const { data: filesData, isLoading: filesLoading } = useKBFilesQuery()
  const files = filesData?.files ?? []

  const activeFile = useMemo(() => files.find((f) => f.name === selectedFile), [files, selectedFile])
  const features = activeFile?.features ?? []

  // Resolve query path based on whether a feature is selected
  const queryPath = useMemo(() => {
    if (!selectedFile) return null
    if (selectedFeature) {
      return `${activeFile?.slug}/references/${selectedFeature}/${selectedTab}`
    }
    return selectedFile
  }, [selectedFile, selectedFeature, selectedTab, activeFile])

  const {
    data: contentData,
    isLoading: contentLoading,
    error: contentError,
  } = useKBFileContentQuery(queryPath)

  const rawContent = contentData?.content ?? ''
  const { content, metadata } = useMemo(() => parseMarkdown(rawContent), [rawContent])

  const activeFeatureObj = useMemo(
    () => features.find((f) => f.name === selectedFeature),
    [features, selectedFeature]
  )
  const availableTabs = activeFeatureObj?.files ?? []

  const handleSelectFile = (fileName: string) => {
    setSelectedFile(fileName)
    setSelectedFeature(null)
    setSelectedTab('index.md')
    setExpandedFiles((prev) => ({ ...prev, [fileName]: !prev[fileName] }))
  }

  const handleSelectFeature = (fileName: string, featureName: string, featFiles: string[]) => {
    setSelectedFile(fileName)
    setSelectedFeature(featureName)
    const defaultTab = featFiles.includes('index.md') ? 'index.md' : featFiles[0] || 'index.md'
    setSelectedTab(defaultTab)
  }

  const toggleExpandFile = (fileName: string, e: React.MouseEvent) => {
    e.stopPropagation()
    setExpandedFiles((prev) => ({ ...prev, [fileName]: !prev[fileName] }))
  }

  // Format slug name into user-readable title
  const formatSlug = (slug: string) => {
    if (slug.startsWith('http')) {
      // Clean up startech website URLs or similar
      const urlText = slug
        .replace(/^https?w*/g, '')
        .replace(/startechcombd/g, '')
        .replace(/-camerasrsltid.*/g, '')
        .replace(/-/g, ' ')
        .trim()
      if (urlText) {
        return urlText.charAt(0).toUpperCase() + urlText.slice(1)
      }
    }
    return slug
      .replace(/\.md$/, '')
      .replace(/-/g, ' ')
      .replace(/\b\w/g, (c) => c.toUpperCase())
  }

  const loading = filesLoading

  if (loading) {
    return (
      <div className="space-y-4 animate-pulse">
        <h2 className="text-2xl font-bold">Knowledge Base</h2>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 rounded-lg border border-border bg-card" />
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header Area */}
      <div className="flex items-center justify-between pb-4 border-b border-border/50">
        <div>
          <h2 className="text-2xl font-bold flex items-center gap-2">
            <BookMarked className="w-6 h-6 text-primary" />
            Knowledge Base Browser
          </h2>
          <p className="text-xs text-muted-foreground mt-1">
            Browse structured knowledge assets generated from pipeline runs.
          </p>
        </div>
        <span className="text-xs bg-primary/10 text-primary border border-primary/20 rounded-full px-2.5 py-1 font-medium">
          {files.length} {files.length === 1 ? 'asset' : 'assets'}
        </span>
      </div>

      {files.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border p-16 text-center bg-card/30">
          <BookOpen className="w-12 h-12 mx-auto mb-4 text-muted-foreground/60" />
          <h3 className="font-semibold text-lg mb-1">No Knowledge Bases</h3>
          <p className="text-sm text-muted-foreground max-w-sm mx-auto">
            Run the generator on a topic first. Once completed, the documentation will automatically appear here.
          </p>
        </div>
      ) : (
        <div className="flex gap-6 items-start">
          {/* Left Navigation Tree */}
          <div className="w-80 shrink-0 space-y-3">
            <div className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider px-1">
              Knowledge Articles
            </div>
            <div className="space-y-2 max-h-[calc(100vh-220px)] overflow-y-auto pr-1">
              {files.map((file) => {
                const isExpanded = expandedFiles[file.name]
                const isSelected = selectedFile === file.name && !selectedFeature

                return (
                  <div
                    key={file.name}
                    className={`rounded-xl border transition-all duration-200 overflow-hidden ${
                      selectedFile === file.name
                        ? 'border-primary/40 shadow-sm bg-primary/[0.01]'
                        : 'border-border bg-card hover:border-border-hover'
                    }`}
                  >
                    {/* Header item */}
                    <div
                      onClick={() => handleSelectFile(file.name)}
                      className={`flex items-center gap-3 p-3.5 cursor-pointer transition-colors ${
                        isSelected ? 'bg-primary/5' : 'hover:bg-accent/40'
                      }`}
                    >
                      <button
                        onClick={(e) => toggleExpandFile(file.name, e)}
                        className="p-0.5 hover:bg-muted rounded transition-colors text-muted-foreground"
                      >
                        {file.features && file.features.length > 0 ? (
                          isExpanded ? (
                            <ChevronDown className="w-3.5 h-3.5" />
                          ) : (
                            <ChevronRight className="w-3.5 h-3.5" />
                          )
                        ) : (
                          <FileText className="w-3.5 h-3.5" />
                        )}
                      </button>

                      <div className="flex-1 min-w-0">
                        <p className={`font-semibold text-sm leading-snug truncate ${isSelected ? 'text-primary' : 'text-foreground'}`}>
                          {formatSlug(file.slug || file.name)}
                        </p>
                        <div className="flex items-center gap-2 mt-1 text-[10px] text-muted-foreground">
                          <span className="flex items-center gap-0.5">
                            <Clock className="w-2.5 h-2.5" />
                            {file.modified ? new Date(file.modified).toLocaleDateString() : ''}
                          </span>
                          <span>·</span>
                          <span className="flex items-center gap-0.5">
                            <HardDrive className="w-2.5 h-2.5" />
                            {(file.size / 1024).toFixed(1)}KB
                          </span>
                        </div>
                      </div>
                    </div>

                    {/* Expandable sub-items (Features) */}
                    {isExpanded && file.features && file.features.length > 0 && (
                      <div className="border-t border-border/40 bg-muted/20 pb-2.5 pt-1.5 px-3 space-y-1">
                        <div className="text-[9px] font-bold text-muted-foreground/80 uppercase tracking-wider pl-6 mb-1">
                          Features Reference
                        </div>
                        {/* Main Overview link within Expanded Card */}
                        <div
                          onClick={() => {
                            setSelectedFile(file.name)
                            setSelectedFeature(null)
                          }}
                          className={`flex items-center gap-2 py-1.5 px-2.5 rounded-lg text-xs cursor-pointer transition-colors ${
                            selectedFile === file.name && !selectedFeature
                              ? 'bg-primary/10 text-primary font-medium'
                              : 'text-muted-foreground hover:bg-accent/50 hover:text-foreground'
                          }`}
                        >
                          <Compass className="w-3.5 h-3.5 pl-0.5" />
                          <span>Main Overview</span>
                        </div>
                        {/* Feature Sub-folders */}
                        {file.features.map((feat) => {
                          const isFeatSelected =
                            selectedFile === file.name && selectedFeature === feat.name
                          return (
                            <div
                              key={feat.name}
                              onClick={() => handleSelectFeature(file.name, feat.name, feat.files)}
                              className={`flex items-center gap-2 py-1.5 px-2.5 rounded-lg text-xs cursor-pointer transition-all ${
                                isFeatSelected
                                  ? 'bg-primary/10 text-primary font-medium'
                                  : 'text-muted-foreground hover:bg-accent/50 hover:text-foreground'
                              }`}
                            >
                              <CornerDownRight className="w-3.5 h-3.5 text-muted-foreground/50 shrink-0" />
                              <span className="truncate">
                                {feat.name
                                  .replace(/-/g, ' ')
                                  .replace(/\b\w/g, (c) => c.toUpperCase())}
                              </span>
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>

          {/* Right Content View */}
          <div className="flex-1 min-w-0 bg-card rounded-2xl border border-border p-6 shadow-sm min-h-[calc(100vh-220px)] max-h-[calc(100vh-220px)] overflow-y-auto">
            {!selectedFile ? (
              <div className="flex flex-col items-center justify-center h-full text-center py-24">
                <Compass className="w-12 h-12 mb-3 text-muted-foreground/40 animate-pulse" />
                <h4 className="font-semibold text-muted-foreground">No Document Selected</h4>
                <p className="text-xs text-muted-foreground/80 max-w-xs mt-1">
                  Select a knowledge article or feature from the list on the left to start reading.
                </p>
              </div>
            ) : contentLoading ? (
              <div className="space-y-4 animate-pulse">
                <div className="h-6 w-1/3 bg-muted rounded" />
                <div className="h-4 w-1/4 bg-muted rounded" />
                <div className="space-y-2 pt-4">
                  <div className="h-4 w-full bg-muted rounded" />
                  <div className="h-4 w-5/6 bg-muted rounded" />
                  <div className="h-4 w-4/5 bg-muted rounded" />
                </div>
              </div>
            ) : contentError ? (
              <div className="text-center py-12 text-destructive">
                <ShieldAlert className="w-10 h-10 mx-auto mb-2" />
                <p className="font-semibold">Error Loading Content</p>
                <p className="text-xs opacity-80 mt-1">Could not fetch the selected document section.</p>
              </div>
            ) : (
              <div className="space-y-6">
                {/* Meta details / Breadcrumb header */}
                <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border/40">
                  <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <span>{formatSlug(activeFile?.slug || '')}</span>
                    {selectedFeature && (
                      <>
                        <ChevronRight className="w-3 h-3 text-muted-foreground/60" />
                        <span className="text-foreground font-medium">
                          {selectedFeature
                            .replace(/-/g, ' ')
                            .replace(/\b\w/g, (c) => c.toUpperCase())}
                        </span>
                        <ChevronRight className="w-3 h-3 text-muted-foreground/60" />
                        <span className="text-primary font-semibold">
                          {(TAB_META[selectedTab as keyof typeof TAB_META] || { label: selectedTab }).label}
                        </span>
                      </>
                    )}
                  </div>

                  {/* Topic web link */}
                  {metadata.topic && (
                    <a
                      href={metadata.topic}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                    >
                      Source Topic URL
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>

                {/* Metadata Card (Overview only) */}
                {!selectedFeature && (metadata.model || metadata.generated_at) && (
                  <div className="p-4 rounded-xl bg-muted/30 border border-border/40 space-y-3.5">
                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
                      {metadata.model && (
                        <div className="flex items-center gap-2.5">
                          <div className="p-1.5 rounded-lg bg-primary/10 text-primary">
                            <Cpu className="w-4 h-4" />
                          </div>
                          <div>
                            <div className="text-[10px] text-muted-foreground uppercase font-bold">Generation Model</div>
                            <div className="text-xs font-semibold text-foreground mt-0.5">{metadata.model}</div>
                          </div>
                        </div>
                      )}

                      {metadata.generated_at && (
                        <div className="flex items-center gap-2.5">
                          <div className="p-1.5 rounded-lg bg-purple-500/10 text-purple-500">
                            <Calendar className="w-4 h-4" />
                          </div>
                          <div>
                            <div className="text-[10px] text-muted-foreground uppercase font-bold">Generated At</div>
                            <div className="text-xs font-semibold text-foreground mt-0.5">
                              {new Date(metadata.generated_at).toLocaleString()}
                            </div>
                          </div>
                        </div>
                      )}

                      {metadata.swarm_version && (
                        <div className="flex items-center gap-2.5">
                          <div className="p-1.5 rounded-lg bg-orange-500/10 text-orange-500">
                            <Terminal className="w-4 h-4" />
                          </div>
                          <div>
                            <div className="text-[10px] text-muted-foreground uppercase font-bold">Swarm Version</div>
                            <div className="text-xs font-semibold text-foreground mt-0.5">v{metadata.swarm_version}</div>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Key Concepts, Dependencies, Core Utils */}
                    {(metadata.keyConcepts || metadata.dependencies || metadata.coreUtils) && (
                      <div className="border-t border-border/30 pt-3 space-y-3">
                        {metadata.keyConcepts && metadata.keyConcepts.length > 0 && (
                          <div className="flex items-start gap-2 text-xs">
                            <span className="font-bold text-muted-foreground w-24 shrink-0 flex items-center gap-1">
                              <Tag className="w-3 h-3" /> Key Concepts:
                            </span>
                            <div className="flex flex-wrap gap-1.5">
                              {metadata.keyConcepts.map((concept) => (
                                <span key={concept} className="bg-primary/5 text-primary border border-primary/10 rounded px-2 py-0.5 text-[11px] font-medium">
                                  {concept}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {metadata.dependencies && metadata.dependencies.length > 0 && (
                          <div className="flex items-start gap-2 text-xs">
                            <span className="font-bold text-muted-foreground w-24 shrink-0 flex items-center gap-1">
                              <Boxes className="w-3 h-3" /> Dependencies:
                            </span>
                            <div className="flex flex-wrap gap-1.5">
                              {metadata.dependencies.map((dep) => (
                                <span key={dep} className="bg-muted text-muted-foreground border border-border/40 rounded px-2 py-0.5 text-[11px]">
                                  {dep}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {metadata.coreUtils && metadata.coreUtils.length > 0 && (
                          <div className="flex items-start gap-2 text-xs">
                            <span className="font-bold text-muted-foreground w-24 shrink-0 flex items-center gap-1">
                              <Lightbulb className="w-3 h-3" /> Core Utils:
                            </span>
                            <div className="flex flex-wrap gap-1.5">
                              {metadata.coreUtils.map((util) => (
                                <span key={util} className="bg-amber-500/5 text-amber-600 dark:text-amber-400 border border-amber-500/10 rounded px-2 py-0.5 text-[11px]">
                                  {util}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {/* Sub-Feature Tab-bar */}
                {selectedFeature && availableTabs.length > 1 && (
                  <div className="flex border-b border-border/40 pb-px gap-1">
                    {availableTabs.map((tabFile) => {
                      const tabMeta = TAB_META[tabFile as keyof typeof TAB_META] || {
                        label: tabFile.replace(/\.md$/, ''),
                        icon: FileText,
                      }
                      const TabIcon = tabMeta.icon
                      const isTabSelected = selectedTab === tabFile

                      return (
                        <button
                          key={tabFile}
                          onClick={() => setSelectedTab(tabFile)}
                          className={`flex items-center gap-1.5 px-4 py-2 border-b-2 font-medium text-xs transition-all cursor-pointer ${
                            isTabSelected
                              ? 'border-primary text-primary bg-primary/[0.02]'
                              : 'border-transparent text-muted-foreground hover:text-foreground hover:bg-muted/20'
                          }`}
                        >
                          <TabIcon className="w-3.5 h-3.5" />
                          <span>{tabMeta.label}</span>
                        </button>
                      )
                    })}
                  </div>
                )}

                {/* Markdown view content wrapper */}
                <div className="relative pt-1">
                  <StreamingMarkdown text={content} />
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
