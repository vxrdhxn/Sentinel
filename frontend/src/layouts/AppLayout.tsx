import { useState } from 'react'
import { Outlet, ScrollRestoration, useLocation } from 'react-router'

import { useSession } from '../auth/session-context.ts'
import { UserMenu } from '../auth/UserMenu.tsx'
import { Logo } from '../components/Logo.tsx'
import { Link, NavLink } from '../navigation/links.tsx'
import { navItemsFor } from './navigation.ts'
import { NavIcon } from './NavIcon.tsx'

function NavList() {
  const { user } = useSession()
  return (
    <ul className="rail-list">
      {navItemsFor(user).map((item) => (
        <li key={item.to}>
          <NavLink to={item.to} end={item.end ?? false} className="rail-link">
            <NavIcon name={item.icon} />
            {item.label}
          </NavLink>
        </li>
      ))}
    </ul>
  )
}

export function AppLayout() {
  const { pathname } = useLocation()
  // The menu remembers the path it was opened on, so navigating closes it without an effect.
  const [menuOpenedAt, setMenuOpenedAt] = useState<string | null>(null)
  const menuOpen = menuOpenedAt === pathname

  return (
    <div className="with-rail">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>

      <div className="rail">
        <div className="rail-top">
          <Link to="/welcome" className="rail-brand">
            <Logo />
          </Link>
          <button
            type="button"
            aria-expanded={menuOpen}
            aria-controls="mobile-nav"
            onClick={() => {
              setMenuOpenedAt(menuOpen ? null : pathname)
            }}
            className="rail-menu-button"
          >
            {menuOpen ? 'Close menu' : 'Menu'}
          </button>
        </div>

        <nav aria-label="Main" className="rail-wide">
          <NavList />
        </nav>
        <section aria-label="Signed in as" className="rail-wide rail-foot">
          <UserMenu />
        </section>

        {menuOpen && (
          <nav id="mobile-nav" aria-label="Mobile" className="rail-drawer">
            <NavList />
            <div className="rail-foot">
              <UserMenu />
            </div>
          </nav>
        )}
      </div>

      <main id="main-content" className="page-area app-page">
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  )
}
