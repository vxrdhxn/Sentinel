import { useCallback } from 'react'
import { useNavigate, type DataRouter } from 'react-router'

/** Browsers without the View Transitions API change pages instantly. */
export function supportsPageTransitions(): boolean {
  return 'startViewTransition' in document
}

/** Go to a page from code, with the same transition as a link. */
export function usePageNavigate(): (to: string) => void {
  const navigate = useNavigate()
  return useCallback(
    (to: string) => {
      void navigate(to, { viewTransition: supportsPageTransitions() })
    },
    [navigate],
  )
}

/** Leave the login page for the app: the sign-in column is carried over to the sidebar. */
export function useEnterApp(): (to: string) => void {
  const navigate = useNavigate()
  return useCallback(
    (to: string) => {
      document.documentElement.dataset.navigation = 'enter'
      void navigate(to, { replace: true, viewTransition: supportsPageTransitions() })
    },
    [navigate],
  )
}

/** React Router numbers its history entries in `history.state.idx`. */
function historyPosition(): number {
  const state = window.history.state as { idx?: number } | null
  return state?.idx ?? 0
}

/**
 * Record on the root element whether the last navigation went back or forward, so the page
 * transition (styles/motion.css) can run in that direction. Returns a cleanup.
 */
export function trackNavigationDirection(router: Pick<DataRouter, 'subscribe'>): () => void {
  let position = historyPosition()
  return router.subscribe(() => {
    const next = historyPosition()
    if (next === position) return
    document.documentElement.dataset.navigation = next < position ? 'back' : 'forward'
    position = next
  })
}
