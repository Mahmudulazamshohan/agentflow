import type { ComponentType, ReactNode } from 'react'
import { LoadingSpinner } from '@/components/ui/LoadingSpinner'
import { EmptyState } from '@/components/ui/EmptyState'
import { AlertCircle } from 'lucide-react'

export interface WithAsyncOptions<TData> {
  /** Custom loading fallback. Defaults to centered LoadingSpinner. */
  loadingFallback?: ReactNode
  /** Custom error fallback factory. */
  errorFallback?: (error: Error) => ReactNode
  /** Predicate that determines whether data is "empty". Defaults to !data. */
  isEmpty?: (data: TData | undefined) => boolean
  /** Custom empty-state fallback. */
  emptyFallback?: ReactNode
}

export interface WithAsyncInjectedProps<TData> {
  data: TData
}

export interface AsyncWrapperProps<TData> {
  isLoading: boolean
  error: Error | null
  data: TData | undefined
}

/**
 * withAsync — Higher-Order Component
 *
 * Wraps a component so it handles loading / error / empty states
 * before rendering the real component with guaranteed `data`.
 *
 * @example
 * const RunListWithAsync = withAsync(RunList)
 * <RunListWithAsync isLoading={isLoading} error={error} data={runs} />
 */
export function withAsync<TData, TProps extends object>(
  Component: ComponentType<TProps & WithAsyncInjectedProps<TData>>,
  options: WithAsyncOptions<TData> = {}
) {
  const { loadingFallback, errorFallback, isEmpty = (d) => !d, emptyFallback } = options

  function AsyncWrapper(
    props: Omit<TProps, keyof WithAsyncInjectedProps<TData>> & AsyncWrapperProps<TData>
  ) {
    const { isLoading, error, data, ...rest } = props as AsyncWrapperProps<TData> &
      Record<string, unknown>

    if (isLoading) {
      return (
        loadingFallback ?? (
          <div className="flex items-center justify-center py-16">
            <LoadingSpinner size="lg" />
          </div>
        )
      )
    }

    if (error) {
      if (errorFallback) return <>{errorFallback(error)}</>
      return (
        <div className="flex items-center justify-center py-12">
          <EmptyState
            icon={AlertCircle}
            title="Something went wrong"
            description={error.message || 'An unexpected error occurred.'}
            variant="error"
          />
        </div>
      )
    }

    if (isEmpty(data)) {
      return (
        emptyFallback ?? (
          <div className="flex items-center justify-center py-12">
            <EmptyState title="No data available" description="Nothing to display right now." />
          </div>
        )
      )
    }

    return <Component {...(rest as TProps)} data={data as TData} />
  }

  const displayName = Component.displayName || Component.name || 'Component'
  AsyncWrapper.displayName = `withAsync(${displayName})`

  return AsyncWrapper
}
