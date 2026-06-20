import type { ComponentType, ReactNode } from 'react'
import { Lock } from 'lucide-react'

interface WithPermissionOptions {
  /** Rendered when the predicate returns false. Defaults to a lock notice. */
  fallback?: ReactNode
}

/**
 * withPermission — Higher-Order Component
 *
 * Conditionally renders a component based on a boolean predicate.
 * Useful for role/capability guards without cluttering page components.
 *
 * @example
 * const AdminPanel = withPermission(AdminPanelInner, () => user.role === 'admin')
 * <AdminPanel /> // renders nothing (or fallback) when predicate is false
 */
export function withPermission<TProps extends object>(
  Component: ComponentType<TProps>,
  predicate: (props: TProps) => boolean,
  options: WithPermissionOptions = {}
): ComponentType<TProps> {
  const { fallback } = options

  function WithPermissionWrapper(props: TProps) {
    if (!predicate(props)) {
      if (fallback !== undefined) return <>{fallback}</>
      return (
        <div className="flex items-center justify-center gap-2 rounded-lg border border-border/30 bg-muted/10 px-4 py-3 text-xs text-muted-foreground">
          <Lock className="h-3.5 w-3.5 opacity-60" />
          <span>You don't have permission to view this content.</span>
        </div>
      )
    }

    return <Component {...props} />
  }

  const displayName = Component.displayName || Component.name || 'Component'
  WithPermissionWrapper.displayName = `withPermission(${displayName})`

  return WithPermissionWrapper
}
