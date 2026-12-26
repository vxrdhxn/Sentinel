import { Navigate, useLocation } from 'react-router'

import { useAuthOptions } from '../api/queries.ts'
import { safeRedirect, type LoginLocationState } from '../auth/redirect.ts'
import { SignInForm } from '../auth/SignInForm.tsx'
import { useCarryIntoApp } from '../auth/useCarryIntoApp.ts'
import { EntryLayout } from '../layouts/EntryLayout.tsx'
import { Link } from '../navigation/links.tsx'
import { SecondPass } from '../story/SecondPass.tsx'

const NOTICES: Record<NonNullable<LoginLocationState['reason']>, string> = {
  expired: 'Your session has expired. Please sign in again.',
  signed_out: 'You have been signed out.',
}

/** Sign-in, beside the lamp to play with. The landing page tells the whole story. */
export function LoginPage() {
  const options = useAuthOptions()
  const location = useLocation()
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
          <SignInForm />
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
      <div className="px-gutter pt-8 pb-12 lg:pt-0">
        <SecondPass />
        <p className="mt-10">
          <Link to="/welcome" className="text-accent">
            See how Sentinel works
          </Link>
        </p>
      </div>
    </EntryLayout>
  )
}
