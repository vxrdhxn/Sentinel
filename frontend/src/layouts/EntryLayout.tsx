import type { ReactNode } from 'react'
import { ScrollRestoration } from 'react-router'

import { Logo } from '../components/Logo.tsx'
import { Link } from '../navigation/links.tsx'
import { warmPages } from '../pages/lazyPages.ts'
import { useTheme } from '../theme/theme-context.ts'
import { ThemeToggle } from '../theme/ThemeToggle.tsx'

interface EntryLayoutProps {
  title: ReactNode
  /** Heading of the form column. */
  formTitle: string
  form: ReactNode
  children: ReactNode
}

/**
 * Signed-out pages: a form in a column that stays in view, and a story beside it. On small
 * screens the form comes right after the title.
 */
export function EntryLayout({ title, formTitle, form, children }: EntryLayoutProps) {
  // The story is always blue; the form follows the reader's theme, like the app behind it.
  const { resolved } = useTheme()
  return (
    <main
      data-theme="electric"
      className="bg-bg text-fg lg:grid lg:min-h-dvh lg:grid-cols-[minmax(0,1fr)_22rem] lg:grid-rows-[auto_1fr]"
    >
      <header className="entry-title px-gutter pt-6 pb-8 lg:pt-8">
        <Link to="/welcome" className="inline-block">
          <Logo />
        </Link>
        <h1 className="mt-10 font-display text-headline font-medium tracking-tighter">{title}</h1>
      </header>

      <div
        data-theme={resolved}
        className="border-y border-border bg-surface text-fg lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:border-y-0 lg:border-l"
      >
        <section
          aria-labelledby="entry-form-heading"
          // Whoever starts on the form is about to need the app.
          onFocus={() => void warmPages()}
          className="margin-column flex flex-col gap-6 bg-surface px-gutter py-8 lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto"
        >
          <h2 id="entry-form-heading" className="text-xl font-semibold tracking-tight">
            {formTitle}
          </h2>
          {form}
          <div className="lg:mt-auto">
            <ThemeToggle />
          </div>
        </section>
      </div>

      <div className="page-area min-w-0 lg:col-start-1">{children}</div>
      <ScrollRestoration />
    </main>
  )
}
