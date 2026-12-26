import { CopiesScene } from '../story/CopiesScene.tsx'
import { RiskScene } from '../story/RiskScene.tsx'
import { SlabFan } from './art/SlabFan.tsx'
import { EnterLink } from './EnterLinks.tsx'
import { GovernanceScene } from './GovernanceScene.tsx'
import { IntegrationsScene } from './IntegrationsScene.tsx'
import { ProductPanel } from './ProductPanel.tsx'

/** The dashboard in the dark, and four parts of it to try. */
export function ProductScene() {
  return (
    <section
      id="features"
      data-theme="dark"
      aria-labelledby="features-heading"
      className="night landing-anchor bg-bg text-fg"
    >
      <div className="night-stage">
        <SlabFan look="night" className="night-art" />
        <div className="relative px-gutter text-center">
          <h2
            id="features-heading"
            className="mx-auto max-w-3xl font-display text-headline font-medium tracking-tighter text-balance"
          >
            Every leaked secret, on one screen
          </h2>
          <div className="mt-8">
            <EnterLink />
          </div>
        </div>
        <div className="night-product">
          <ProductPanel />
        </div>
        <p className="night-text mx-auto max-w-3xl px-gutter font-display text-headline font-medium tracking-tighter">
          Each finding has its owner, its reasons and its history,{' '}
          <span className="text-muted">and a later scan decides whether it is really gone.</span>
        </p>
      </div>
      <div className="bento mx-auto max-w-6xl px-gutter pb-section">
        <RiskScene />
        <CopiesScene />
        <GovernanceScene />
        <IntegrationsScene />
      </div>
    </section>
  )
}
