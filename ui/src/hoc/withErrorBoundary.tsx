import type { ComponentType, ReactNode } from 'react'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'

/**
 * withErrorBoundary — Higher-Order Component
 *
 * Wraps a component in an ErrorBoundary so render errors are caught
 * gracefully. Compose this at the feature boundary level.
 *
 * @example
 * const SafeDashboard = withErrorBoundary(DashboardPage)
 * const SafeDashboardWithFallback = withErrorBoundary(DashboardPage, <p>Oops!</p>)
 */
export function withErrorBoundary<TProps extends object>(
  Component: ComponentType<TProps>,
  fallback?: ReactNode
): ComponentType<TProps> {
  function WithErrorBoundaryWrapper(props: TProps) {
    return (
      <ErrorBoundary fallback={fallback}>
        <Component {...props} />
      </ErrorBoundary>
    )
  }

  const displayName = Component.displayName || Component.name || 'Component'
  WithErrorBoundaryWrapper.displayName = `withErrorBoundary(${displayName})`

  return WithErrorBoundaryWrapper
}
