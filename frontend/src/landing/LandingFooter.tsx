import { EnterLink, JoinLink } from './EnterLinks.tsx'
import { REPOSITORY } from './repository.ts'

const COLUMNS = [
  {
    title: 'On this page',
    links: [
      { label: 'The dashboard', href: '#dashboard' },
      { label: 'How it works', href: '#how-it-works' },
      { label: 'Sources', href: '#sources' },
      { label: 'Try it', href: '#features' },
    ],
  },
  {
    title: 'Project',
    links: [
      { label: 'Source on GitHub', href: REPOSITORY },
      { label: 'Read the guide', href: `${REPOSITORY}#readme` },
      { label: 'Licence', href: `${REPOSITORY}/blob/main/LICENSE` },
    ],
  },
]

/** Links, and the name as wide as the screen. */
export function LandingFooter() {
  return (
    <footer className="footer">
      <div className="footer-links px-gutter">
        <div>
          <h2 className="footer-title">Find out what your history still holds</h2>
          <div className="flex">
            <EnterLink className="footer-pill" />
            <JoinLink className="footer-square" />
          </div>
        </div>
        {COLUMNS.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <h2 className="footer-title">{column.title}</h2>
            <ul className="space-y-1.5 text-sm">
              {column.links.map((link) => (
                <li key={link.label}>
                  <a href={link.href} className="footer-link">
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        ))}
        <div>
          <h2 className="footer-title">Built with</h2>
          <p className="max-w-56 text-sm">
            Python, FastAPI, PostgreSQL, Gitleaks, React and TypeScript
          </p>
        </div>
      </div>
      <div aria-hidden="true" className="footer-name">
        <span>Sentinel</span>
      </div>
      <div className="footer-under px-gutter">
        <p className="chip">Apache License 2.0</p>
        <p className="chip">The findings, names and secrets on this page are made up</p>
      </div>
    </footer>
  )
}
