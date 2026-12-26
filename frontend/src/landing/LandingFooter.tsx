import { EnterLink } from './EnterLinks.tsx'

const REPOSITORY = 'https://github.com/vxrdhxn/Sentinel'

const COLUMNS = [
  {
    title: 'On this page',
    links: [
      { label: 'How it works', href: '#how-it-works' },
      { label: 'Features', href: '#features' },
      { label: 'Sources', href: '#sources' },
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

/** Two sheets, the second one tucked under the first. */
export function LandingFooter() {
  return (
    <footer data-theme="light" className="footer bg-surface text-fg">
      <div className="footer-sheet">
        <div>
          <h2 className="footer-title">Get started</h2>
          <EnterLink />
        </div>
        {COLUMNS.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <h2 className="footer-title">{column.title}</h2>
            <ul className="space-y-2">
              {column.links.map((link) => (
                <li key={link.label}>
                  <a href={link.href} className="landing-chapter">
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        ))}
        <div>
          <h2 className="footer-title">Built with</h2>
          <p className="max-w-64">Python, FastAPI, PostgreSQL, Gitleaks, React and TypeScript</p>
        </div>
      </div>
      <div className="footer-under">
        <p>Sentinel. Open source under the Apache License 2.0.</p>
        <p>The findings, names and secrets on this page are made up.</p>
      </div>
    </footer>
  )
}
