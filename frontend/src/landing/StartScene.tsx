import { EnterLinks } from './EnterLinks.tsx'
import { ProductPanel } from './ProductPanel.tsx'

/** The end of the page: the way in, with the dashboard looking round the corner. */
export function StartScene() {
  return (
    <section aria-labelledby="start-heading" className="start-chapter px-gutter py-5">
      <div data-theme="dark" className="start bg-surface text-fg">
        <div className="start-text">
          <p className="chip">Open source</p>
          <h2
            id="start-heading"
            className="mt-10 mb-5 font-display text-headline font-normal tracking-tighter text-balance"
          >
            Start with one repository
          </h2>
          <p className="mb-9 max-w-sm text-balance text-muted">
            Start scans from the dashboard, the command line, your CI pipeline, or a push.
          </p>
          <EnterLinks />
          <p aria-hidden="true" className="hand mt-6">
            your servers, your data
          </p>
        </div>
        <div className="start-product">
          <ProductPanel />
        </div>
      </div>
    </section>
  )
}
