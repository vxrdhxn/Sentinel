import { useRef } from 'react'
import { Navigate, useLocation } from 'react-router'

import { useAuthOptions } from '../api/queries.ts'
import { safeRedirect, type LoginLocationState } from '../auth/redirect.ts'
import { SignInForm } from '../auth/SignInForm.tsx'
import { useCarryIntoApp } from '../auth/useCarryIntoApp.ts'
import { EntryLayout } from '../layouts/EntryLayout.tsx'
import { Link } from '../navigation/links.tsx'
import { CopiesScene } from '../story/CopiesScene.tsx'
import { EndingScene } from '../story/EndingScene.tsx'
import { PlacesScene } from '../story/PlacesScene.tsx'
import { RiskScene } from '../story/RiskScene.tsx'
import { SecondPass } from '../story/SecondPass.tsx'

const NOTICES: Record<NonNullable<LoginLocationState['reason']>, string> = {
  expired: 'Your session has expired. Please sign in again.',
  signed_out: 'You have been signed out.',
}

/** Sign-in, and the product's story for people who do not know it yet. */
export function LoginPage() {
  const options = useAuthOptions()
  const location = useLocation()
  const emailRef = useRef<HTMLInputElement>(null)
  const state = (location.state ?? {}) as LoginLocationState
  const destination = safeRedirect(state.from)
  const wasSignedIn = useCarryIntoApp(destination)

  if (wasSignedIn) return <Navigate to={destination} replace />

  return (
    <EntryLayout
      title={
        <>
          Finds leaked credentials.
          <br />
          Proves they are gone.
        </>
      }
      formTitle="Sign in to Sentinel"
      form={
        <>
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
        </>
      }
    >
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
    </EntryLayout>
  )
}
