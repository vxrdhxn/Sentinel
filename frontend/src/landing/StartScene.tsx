import { SlabFan } from './art/SlabFan.tsx'
import { EnterLinks } from './EnterLinks.tsx'

/** The end of the page: the way in, in the middle of the slabs. */
export function StartScene() {
  return (
    <section
      data-theme="light"
      aria-labelledby="start-heading"
      className="start curtain bg-surface text-accent"
    >
      <SlabFan look="frost" className="start-art" />
      <div className="start-card bg-surface">
        <h2
          id="start-heading"
          className="font-display text-title font-medium tracking-tight text-balance"
        >
          Start with one repository
        </h2>
        <p className="mt-3 mb-7 text-sm text-balance text-muted">
          Start scans from the dashboard, the command line, your CI pipeline, or a push.
        </p>
        <EnterLinks />
      </div>
    </section>
  )
}
