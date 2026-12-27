import { useEffect, useState } from 'react'

import { Logo } from '../components/Logo.tsx'
import { EnterLink, JoinLink } from './EnterLinks.tsx'
import { REPOSITORY } from './repository.ts'

const CHAPTERS = [
  { href: '#dashboard', label: 'The dashboard' },
  { href: '#how-it-works', label: 'How it works' },
  { href: '#sources', label: 'Sources' },
  { href: '#features', label: 'Try it' },
]

const PROJECT = [
  { href: REPOSITORY, label: 'Source on GitHub' },
  { href: `${REPOSITORY}#readme`, label: 'Read the guide' },
  { href: `${REPOSITORY}/blob/main/LICENSE`, label: 'Licence' },
]

/** A dark bar that floats over the page and grows into a menu. */
export function LandingHeader() {
  const [open, setOpen] = useState(false)

  function close() {
    setOpen(false)
  }

  useEffect(() => {
    if (!open) return
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <>
      <div className="menu-shade" data-open={open} onClick={close} />
      <header data-theme="dark" data-open={open} className="landing-header text-fg">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-(--z-skip-link) focus:rounded-sm focus:bg-fg focus:px-4 focus:py-2 focus:text-bg"
        >
          Skip to content
        </a>
        <div className="landing-bar">
          <button
            type="button"
            aria-expanded={open}
            aria-controls="landing-menu"
            onClick={() => {
              setOpen(!open)
            }}
            className="menu-button"
          >
            <span aria-hidden="true" className="menu-lines" />
            <span className="max-sm:sr-only">Menu</span>
          </button>
          <p className="landing-brand">
            <Logo />
          </p>
          <div className="flex">
            <EnterLink className="bar-pill" brief />
            <JoinLink className="bar-square" />
          </div>
        </div>
        <div id="landing-menu" className="menu-panel" inert={!open}>
          <div className="menu-inside">
            <nav aria-label="Chapters" className="menu-card">
              <h2 className="chip">On this page</h2>
              <ul>
                {CHAPTERS.map((chapter) => (
                  <li key={chapter.href}>
                    <a href={chapter.href} onClick={close} className="menu-link">
                      {chapter.label}
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
            <nav aria-label="Project links" className="menu-card menu-card-bare">
              <h2 className="chip">Project</h2>
              <ul>
                {PROJECT.map((link) => (
                  <li key={link.href}>
                    <a href={link.href} className="menu-link">
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
            <div className="menu-card menu-promo">
              <p className="chip">Open source</p>
              <p className="text-title tracking-tight">Runs on your own servers</p>
              <div className="flex flex-wrap justify-center">
                <EnterLink className="bar-pill" />
                <JoinLink className="bar-square" />
              </div>
            </div>
          </div>
        </div>
      </header>
    </>
  )
}
