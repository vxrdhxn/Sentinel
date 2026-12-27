import { Navigate } from 'react-router'

import { useAuthOptions } from '../api/queries.ts'
import { RoleCards } from '../auth/RoleCards.tsx'
import { RegisterForm } from '../auth/RegisterForm.tsx'
import { useCarryIntoApp } from '../auth/useCarryIntoApp.ts'
import { ErrorState } from '../components/ErrorState.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import { EntryLayout } from '../layouts/EntryLayout.tsx'
import { Link } from '../navigation/links.tsx'

/** The form, or why there is none: administrators can turn self-registration off. */
function Registration() {
  const options = useAuthOptions()

  if (options.isPending) {
    // About as tall as the form, so the page below does not jump when it arrives.
    return (
      <div className="min-h-84">
        <LoadingState label="Loading…" />
      </div>
    )
  }
  if (options.isError) {
    return (
      <ErrorState
        title="Could not load the form"
        message={options.error.message}
        onRetry={() => void options.refetch()}
      />
    )
  }
  if (!options.data.self_registration) {
    return (
      <p className="text-sm text-muted">
        Accounts are created by an administrator. Ask yours for access.
      </p>
    )
  }
  return <RegisterForm />
}

/** Self-registration (#127). New accounts are read-only viewers until an admin promotes them. */
export function RegisterPage() {
  const wasSignedIn = useCarryIntoApp('/')

  if (wasSignedIn) return <Navigate to="/" replace />

  return (
    <EntryLayout
      title="Sign up for Sentinel"
      lead="New accounts can look at everything. An administrator can let you do more."
      colour="neon"
      form={
        <>
          <Registration />
          <p className="text-sm text-muted">
            Already have an account?{' '}
            <Link to="/login" className="text-accent-ink">
              Log in
            </Link>
          </p>
        </>
      }
    >
      <p className="entry-words">Everyone can look. Fewer can touch.</p>
      <RoleCards />
    </EntryLayout>
  )
}
