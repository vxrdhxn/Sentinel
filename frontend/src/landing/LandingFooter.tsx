import { ThemeToggle } from '../theme/ThemeToggle.tsx'

export function LandingFooter() {
  return (
    <footer className="flex flex-wrap items-center justify-between gap-6 px-gutter py-8 text-sm">
      <p className="text-muted">Sentinel. Open source, Apache 2.0.</p>
      <a href="https://github.com/vxrdhxn/Sentinel" className="text-accent">
        Source on GitHub
      </a>
      <ThemeToggle />
    </footer>
  )
}
