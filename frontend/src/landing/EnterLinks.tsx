import { useAuthOptions } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { callClass, primaryButtonClass, primaryCallClass } from '../components/styles.ts'
import { Link } from '../navigation/links.tsx'

/** The way into the app: the sign-in page, or the dashboard for someone already signed in. */
export function EnterLink({ className = primaryButtonClass }: { className?: string }) {
  const signedIn = useSession().status === 'authenticated'
  return (
    <Link to={signedIn ? '/' : '/login'} className={className}>
      {signedIn ? 'Open the dashboard' : 'Sign in'}
    </Link>
  )
}

/** Signing in, and creating an account where the server allows it. */
export function EnterLinks() {
  const options = useAuthOptions()
  const signedIn = useSession().status === 'authenticated'
  return (
    <div className="flex flex-wrap justify-center gap-3">
      <EnterLink className={primaryCallClass} />
      {!signedIn && options.data?.self_registration === true && (
        <Link to="/register" className={callClass}>
          Create an account
        </Link>
      )}
    </div>
  )
}
