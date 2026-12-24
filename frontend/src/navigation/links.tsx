import {
  Link as RouterLink,
  NavLink as RouterNavLink,
  type LinkProps,
  type NavLinkProps,
} from 'react-router'

import { supportsPageTransitions } from './transitions.ts'

/** React Router's Link, with the app's page transition. Use this for links between pages. */
export function Link(props: LinkProps) {
  return <RouterLink viewTransition={supportsPageTransitions()} {...props} />
}

/** React Router's NavLink, with the app's page transition. */
export function NavLink(props: NavLinkProps) {
  return <RouterNavLink viewTransition={supportsPageTransitions()} {...props} />
}
