import { isRouteErrorResponse, useRouteError } from 'react-router'

import { ErrorState } from '../components/ErrorState.tsx'

/** Shown when rendering or loading a route throws. Never displays raw error details. */
export function RouteErrorPage() {
  const error = useRouteError()
  const message = isRouteErrorResponse(error)
    ? `The request failed with status ${String(error.status)}.`
    : 'An unexpected error occurred while loading this page.'

  return (
    <div className="mx-auto max-w-lg px-4 py-16">
      <ErrorState
        message={message}
        onRetry={() => {
          window.location.reload()
        }}
      />
    </div>
  )
}
