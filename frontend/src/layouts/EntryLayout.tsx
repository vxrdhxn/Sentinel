import type { ReactNode } from 'react'
import { ScrollRestoration } from 'react-router'

import { Logo } from '../components/Logo.tsx'
import { Link } from '../navigation/links.tsx'
import { warmPages } from '../pages/lazyPages.ts'

interface EntryLayoutProps {
  title: string
  /** One sentence under the title. */
  lead: string
  form: ReactNode
  /** The colour of the panel beside the form. */
  colour: 'purple' | 'neon'
  /** What is on that panel. */
  children: ReactNode
}

/** Signing in and signing up: the form in the middle of one half, a coloured panel on the other. */
export function EntryLayout({ title, lead, form, colour, children }: EntryLayoutProps) {
  return (
    <main data-theme="dark" className="entry signed-out page-area text-fg">
      <div className="entry-side">
        <header className="flex items-center justify-between gap-4">
          <Link to="/welcome" className="inline-block">
            <Logo />
          </Link>
          <Link to="/welcome" className="text-sm text-accent-ink">
            See how Sentinel works
          </Link>
        </header>
        <section
          aria-labelledby="entry-heading"
          // Whoever starts on the form is about to need the app.
          onFocus={() => void warmPages()}
          className="entry-form"
        >
          <h1
            id="entry-heading"
            className="text-headline font-normal tracking-tighter text-balance"
          >
            {title}
          </h1>
          <p className="mt-3 mb-9 text-muted">{lead}</p>
          <div className="grid gap-6">{form}</div>
        </section>
      </div>
      <div className="entry-panel" data-colour={colour}>
        {children}
      </div>
      <ScrollRestoration />
    </main>
  )
}
