import { ThemeToggle } from '../theme/ThemeToggle.tsx'
import { EnterLink } from './EnterLinks.tsx'

const CHAPTERS = [
  { href: '#how-it-works', label: 'How it works' },
  { href: '#features', label: 'Features' },
  { href: '#inside', label: 'Inside' },
]

export function LandingHeader() {
  return (
    <header className="landing-header sticky top-0 z-(--z-navigation) flex items-center gap-6 border-b border-border bg-bg px-gutter">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-(--z-skip-link) focus:bg-surface focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <p className="font-display text-lg font-semibold tracking-tight">Sentinel</p>
      <nav aria-label="On this page" className="ml-auto hidden md:block">
        <ul className="flex gap-6 text-sm font-medium">
          {CHAPTERS.map((chapter) => (
            <li key={chapter.href}>
              <a href={chapter.href} className="landing-chapter py-2">
                {chapter.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="ml-auto flex items-center gap-4 md:ml-0">
        <div className="hidden sm:block">
          <ThemeToggle />
        </div>
        <EnterLink />
      </div>
    </header>
  )
}
