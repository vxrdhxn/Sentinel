import { EnterLink } from './EnterLinks.tsx'
import { ProductPanel } from './ProductPanel.tsx'

/** The dashboard, on a pale oval. */
export function DashboardScene() {
  return (
    <section id="dashboard" aria-labelledby="dashboard-heading" className="landing-anchor">
      <div className="relative mx-auto w-fit px-gutter text-center">
        <h2
          id="dashboard-heading"
          className="font-display text-display font-normal tracking-tighter"
        >
          The dashboard
        </h2>
        <p aria-hidden="true" className="hand dashboard-note">
          (example data)
        </p>
      </div>
      <p className="mx-auto mt-6 max-w-md px-gutter text-center text-balance">
        Every leaked secret on one screen, each with its owner, its reasons and its history.
      </p>
      <div className="stadium">
        <div className="stadium-product">
          <ProductPanel />
        </div>
        <p className="mx-auto mt-14 mb-6 max-w-xs text-center text-balance">
          A later scan decides whether a secret is really gone.
        </p>
        <p className="text-center">
          <EnterLink />
        </p>
      </div>
    </section>
  )
}
