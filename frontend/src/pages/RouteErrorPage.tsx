import { isRouteErrorResponse, useLocation, useNavigate, useRouteError } from 'react-router'

import { Button } from '../components/Button.tsx'
import { Link } from '../navigation/links.tsx'

/** Shown when rendering or loading a page throws. Never displays raw error details. */
export function RouteErrorPage() {
  const error = useRouteError()
  const location = useLocation()
  const navigate = useNavigate()
  const message = isRouteErrorResponse(error)
    ? `The request failed with status ${String(error.status)}.`
    : 'An unexpected error stopped this page.'

  /** Opens the same page again. Reloading the browser would sign the user out. */
  function tryAgain() {
    void navigate(location, { replace: true, state: location.state as unknown })
  }

  return (
    <section
      role="alert"
      className="lamp-out flex min-h-[70dvh] flex-col justify-between gap-12 px-gutter py-12"
    >
      <h1 className="text-display font-semibold tracking-tight text-balance">The lamp went out.</h1>
      <div className="flex flex-wrap items-end justify-between gap-8">
        <p className="max-w-prose text-lamp-text">
          {message} The fault is in this screen, not in your scans: those run on the server.
        </p>
        <div className="flex flex-wrap items-center gap-6">
          <Link
            to="/"
            className="text-sm underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-lamp-bright"
          >
            Go to dashboard
          </Link>
          <Button onClick={tryAgain}>Try again</Button>
        </div>
      </div>
    </section>
  )
}

/** The same, for errors that take the navigation down with them. */
export function FullScreenErrorPage() {
  return (
    <main className="min-h-dvh px-gutter py-6">
      <p className="mb-6 font-display text-lg font-semibold tracking-tight">Sentinel</p>
      <RouteErrorPage />
    </main>
  )
}
