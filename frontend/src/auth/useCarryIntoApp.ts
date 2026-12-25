import { useEffect, useState } from 'react'

import { useEnterApp } from '../navigation/transitions.ts'
import { useSession } from './session-context.ts'

/**
 * Opens the app once the visitor signs in, carrying the form column into the sidebar.
 * Returns true if they were signed in before the page opened: redirect them straight away.
 */
export function useCarryIntoApp(destination: string): boolean {
  const enterApp = useEnterApp()
  const signedIn = useSession().status === 'authenticated'
  const [wasSignedIn] = useState(signedIn)

  // The page stays on screen after signing in, so the transition has somewhere to start.
  useEffect(() => {
    if (signedIn && !wasSignedIn) enterApp(destination)
  }, [signedIn, wasSignedIn, enterApp, destination])

  return wasSignedIn
}
