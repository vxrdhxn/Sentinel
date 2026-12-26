import { EnterLinks } from './EnterLinks.tsx'
import { ProductPanel } from './ProductPanel.tsx'

/** The first screen: the dashboard floats apart in layers, and scrolling puts it together. */
export function HeroScene() {
  return (
    <section data-theme="electric" aria-label="What Sentinel does" className="hero bg-bg text-fg">
      <div className="hero-stage">
        <div className="hero-product">
          <ProductPanel floating />
        </div>
        <div className="hero-copy px-gutter">
          <h1 className="font-display text-headline font-medium tracking-tighter text-balance">
            Finds leaked credentials. <br className="max-sm:hidden" />
            Proves they are gone.
          </h1>
          <p className="mx-auto mt-5 max-w-xl text-lg text-balance text-muted">
            Sentinel reads your repositories, clusters and cloud account for passwords and keys, and
            follows each one until a second look finds nothing.
          </p>
          <div className="mt-7">
            <EnterLinks />
          </div>
        </div>
      </div>
    </section>
  )
}
