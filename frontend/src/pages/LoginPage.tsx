import { useEffect, useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router'

import { useAuthOptions } from '../api/queries.ts'
import { safeRedirect, type LoginLocationState } from '../auth/redirect.ts'
import { useSession } from '../auth/session-context.ts'
import { SignInForm } from '../auth/SignInForm.tsx'
import { Link } from '../navigation/links.tsx'
import { useEnterApp } from '../navigation/transitions.ts'
import { CopiesScene } from '../story/CopiesScene.tsx'
import { EndingScene } from '../story/EndingScene.tsx'
import { PlacesScene } from '../story/PlacesScene.tsx'
import { RiskScene } from '../story/RiskScene.tsx'
import { SecondPass } from '../story/SecondPass.tsx'
import { ThemeToggle } from '../theme/ThemeToggle.tsx'

const NOTICES: Record<NonNullable<LoginLocationState['reason']>, string> = {
  expired: 'Your session has expired. Please sign in again.',
  signed_out: 'You have been signed out.',
}

/**
 * Sign-in, and the product's story for people who do not know it yet. The form sits in a
 * column that stays in view while the story scrolls beside it.
 */
export function LoginPage() {
  const session = useSession()
  const options = useAuthOptions()
  const location = useLocation()
  const enterApp = useEnterApp()
  const emailRef = useRef<HTMLInputElement>(null)
  const state = (location.state ?? {}) as LoginLocationState
  const destination = safeRedirect(state.from)
  const signedIn = session.status === 'authenticated'
  const [wasSignedIn] = useState(signedIn)

  // Stay on screen after signing in, so the transition has a page to start from.
  useEffect(() => {
    if (signedIn && !wasSignedIn) enterApp(destination)
  }, [signedIn, wasSignedIn, enterApp, destination])

  if (wasSignedIn) return <Navigate to={destination} replace />

  return (
    <main className="lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:grid-rows-[auto_1fr]">
      <header className="px-gutter pt-6 pb-8 lg:pt-8">
        <p className="font-display text-lg font-semibold tracking-tight">Sentinel</p>
        <h1 className="mt-8 font-display text-headline font-semibold tracking-tight">
          Finds leaked credentials.
          <br />
          Proves they are gone.
        </h1>
      </header>

      <div className="border-y border-border bg-surface lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:border-y-0 lg:border-l">
        <section
          aria-labelledby="sign-in-heading"
          className="margin-column flex flex-col gap-6 bg-surface px-gutter py-8 lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto"
        >
          <h2 id="sign-in-heading" className="text-xl font-semibold tracking-tight">
            Sign in to Sentinel
          </h2>
          {state.reason && (
            <p role="status" className="bg-accent-soft px-3 py-2 text-sm">
              {NOTICES[state.reason]}
            </p>
          )}
          <SignInForm emailRef={emailRef} />
          {options.data?.self_registration === true && (
            <p className="text-sm text-muted">
              No account?{' '}
              <Link to="/register" className="text-accent">
                Create an account
              </Link>
            </p>
          )}
          <div className="lg:mt-auto">
            <ThemeToggle />
          </div>
        </section>
      </div>

      <div className="page-area min-w-0 lg:col-start-1">
        <div className="px-gutter pt-8 lg:pt-0">
          <SecondPass />
        </div>
        <PlacesScene />
        <RiskScene />
        <CopiesScene />
        <EndingScene
          onSignIn={() => {
            emailRef.current?.focus()
          }}
        />
      </div>
    </main>
  )
}
