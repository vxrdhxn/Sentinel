import { buttonClass } from '../components/styles.ts'
import { standing } from './account.ts'
import { useSession } from './session-context.ts'

/** Current user, whose data they are looking at, and sign-out, shown in the app layout. */
export function UserMenu() {
  const { user, signOut } = useSession()
  if (user === null) return null

  return (
    <div className="space-y-2">
      <div className="min-w-0">
        {user.workspace.kind === 'team' && (
          <p className="truncate text-sm font-medium" title={user.workspace.name}>
            {user.workspace.name}
          </p>
        )}
        <p className="truncate text-sm" title={user.email}>
          {user.email}
        </p>
        <p className="text-xs text-muted">{standing(user)}</p>
      </div>
      <button type="button" onClick={signOut} className={`${buttonClass} w-full`}>
        Log out
      </button>
    </div>
  )
}
