import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { AlertCircle, RefreshCw, ChevronRight, ChevronDown, RotateCcw } from 'lucide-react'

interface Props {
  children: ReactNode
  fallback?: ReactNode
}

interface State {
  hasError: boolean
  error: Error | null
  errorInfo: ErrorInfo | null
  showDetails: boolean
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
      showDetails: false,
    }
  }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    this.setState({ errorInfo })
    console.error('ErrorBoundary caught an error:', error, errorInfo)
  }

  resetError = () => {
    this.setState({ hasError: false, error: null, errorInfo: null, showDetails: false })
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback
      }

      return (
        <div className="flex items-center justify-center min-h-[400px] p-6 w-full">
          <div className="glass-card rounded-xl border-rose-500/20 max-w-2xl w-full p-6 sm:p-8 space-y-6 shadow-xl shadow-rose-950/5 relative overflow-hidden">
            {/* Ambient Red Glow */}
            <div className="absolute -right-12 -top-12 w-32 h-32 rounded-full bg-rose-500/5 blur-3xl pointer-events-none" />

            <div className="flex items-start gap-4">
              <div className="w-12 h-12 rounded-xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center shrink-0">
                <AlertCircle className="w-6 h-6 text-rose-400" />
              </div>
              <div className="space-y-1.5">
                <h3 className="text-xl font-bold text-foreground font-display">
                  Something went wrong
                </h3>
                <p className="text-sm text-muted-foreground">
                  An unexpected error occurred during rendering. You can try recovering the view or
                  view technical details.
                </p>
              </div>
            </div>

            {/* Error Message */}
            <div className="rounded-lg bg-rose-500/5 border border-rose-500/15 p-4">
              <code className="text-xs text-rose-300 font-mono break-all font-semibold">
                {this.state.error?.name || 'Error'}: {this.state.error?.message || 'Unknown error'}
              </code>
            </div>

            {/* Expandable Trace details */}
            {this.state.errorInfo?.componentStack && (
              <div className="space-y-2">
                <button
                  type="button"
                  onClick={() => this.setState((prev) => ({ showDetails: !prev }))}
                  className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
                >
                  {this.state.showDetails ? (
                    <ChevronDown className="w-4 h-4" />
                  ) : (
                    <ChevronRight className="w-4 h-4" />
                  )}
                  <span>Technical details</span>
                </button>

                {this.state.showDetails && (
                  <pre className="p-4 rounded-lg bg-black/40 border border-border/40 text-[10px] text-muted-foreground/90 font-mono overflow-auto max-h-48 leading-relaxed">
                    {this.state.error?.stack}
                    {'\n\nComponent Stack:\n'}
                    {this.state.errorInfo.componentStack}
                  </pre>
                )}
              </div>
            )}

            {/* Recovery Actions */}
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={this.resetError}
                className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 transition-all duration-200 active:scale-95 shadow-md shadow-indigo-600/10 cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Try Again</span>
              </button>

              <button
                type="button"
                onClick={() => window.location.reload()}
                className="flex items-center gap-1.5 rounded-lg border border-border/40 bg-muted/20 px-4 py-2 text-xs font-semibold text-muted-foreground hover:text-foreground hover:bg-muted/30 transition-all duration-200 cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Reload Page</span>
              </button>
            </div>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}
