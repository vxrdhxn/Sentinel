import type { RefObject } from 'react'

import { EnterLink } from './EnterLinks.tsx'
import { Logo } from '../components/Logo.tsx'
import { useThemeUnderHeader } from './useThemeUnderHeader.ts'

const CHAPTERS = [
  { href: '#how-it-works', label: 'How it works' },
  { href: '#features', label: 'Features' },
  { href: '#sources', label: 'Sources' },
]

/** A pill that floats over the page and takes on the tone of the section behind it. */
export function LandingHeader({ pageRef }: { pageRef: RefObject<HTMLElement | null> }) {
  const theme = useThemeUnderHeader(pageRef)
  return (
    <header data-theme={theme} className="landing-header text-fg">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-(--z-skip-link) focus:rounded-full focus:bg-surface focus:px-4 focus:py-2"
      >
        Skip to content
      </a>
      <p className="landing-brand">
        <Logo />
      </p>
      <nav aria-label="Chapters" className="hidden md:block">
        <ul className="flex gap-7 text-sm font-medium">
          {CHAPTERS.map((chapter) => (
            <li key={chapter.href}>
              <a href={chapter.href} className="landing-chapter py-2">
                {chapter.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <EnterLink />
    </header>
  )
}
