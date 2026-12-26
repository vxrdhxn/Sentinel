import { useState } from 'react'
import { isRouteErrorResponse, useLocation, useNavigate, useRouteError } from 'react-router'

import { Logo } from '../components/Logo.tsx'
import { Button } from '../components/Button.tsx'
import { PageLoadError } from '../navigation/lazyPage.ts'
import { Link } from '../navigation/links.tsx'

function explain(error: unknown): string {
  if (error instanceof PageLoadError) {
    return 'This page could not be downloaded. Check your connection and try again. If Sentinel was just updated, reload the browser and sign in again.'
  }
  const cause = isRouteErrorResponse(error)
    ? `The request failed with status ${String(error.status)}.`
    : 'An unexpected error stopped this page.'
  return `${cause} The fault is in this screen, not in your scans: those run on the server.`
}

/** Shown when rendering or loading a page throws. Never displays raw error details. */
export function RouteErrorPage() {
  const error = useRouteError()
  const location = useLocation()
  const navigate = useNavigate()
  // Opening the page again gives it a new location key. The button stays busy until that is on
  // screen: the router is done a moment earlier, and a click in between would be lost.
  const [retriedFrom, setRetriedFrom] = useState<string | null>(null)
  const retrying = retriedFrom === location.key

  /** Opens the same page again. Reloading the browser would sign the user out. */
  async function tryAgain() {
    setRetriedFrom(location.key)
    if (error instanceof PageLoadError) await error.retry().catch(() => undefined)
    void navigate(location, { replace: true, state: location.state as unknown })
  }

  return (
    <section
      role="alert"
      className="lamp-out flex min-h-[70dvh] flex-col justify-between gap-12 overflow-clip rounded-lg border border-border px-gutter py-12"
    >
      <h1 className="text-headline font-medium tracking-tight text-balance">The lamp went out.</h1>
      <div className="flex flex-wrap items-end justify-between gap-8">
        <p className="max-w-prose text-lamp-text">{explain(error)}</p>
        <div className="flex flex-wrap items-center gap-6">
          <Link
            to="/"
            className="text-sm underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-lamp-bright"
          >
            Go to dashboard
          </Link>
          <Button loading={retrying} onClick={() => void tryAgain()}>
            Try again
          </Button>
        </div>
      </div>
    </section>
  )
}

/** The same, for errors that take the navigation down with them. */
export function FullScreenErrorPage() {
  return (
    <main className="min-h-dvh px-gutter py-6">
      <p className="mb-6">
        <Logo />
      </p>
      <RouteErrorPage />
    </main>
  )
}
