import type { ReactNode } from 'react'

import { CopiesScene } from '../story/CopiesScene.tsx'
import { RiskScene } from '../story/RiskScene.tsx'
import { GovernanceScene } from './GovernanceScene.tsx'
import { IntegrationsScene } from './IntegrationsScene.tsx'

/** Its box is not there for the layout, only its colours are. */
function Coloured({ theme, children }: { theme: 'light' | 'purple'; children: ReactNode }) {
  return (
    <div data-theme={theme} className="contents text-fg">
      {children}
    </div>
  )
}

/** Four parts of Sentinel to try, in the dark. */
export function TryScene() {
  return (
    <section
      id="features"
      data-theme="dark"
      aria-labelledby="features-heading"
      className="try landing-anchor bg-surface px-gutter py-section text-fg"
    >
      <h2
        id="features-heading"
        className="mx-auto mb-16 max-w-3xl text-center font-display text-headline font-normal tracking-tighter text-balance"
      >
        Try it before you sign in
      </h2>
      <div className="bento mx-auto max-w-6xl">
        <Coloured theme="light">
          <RiskScene />
        </Coloured>
        <Coloured theme="purple">
          <CopiesScene />
        </Coloured>
        <Coloured theme="purple">
          <GovernanceScene />
        </Coloured>
        <Coloured theme="light">
          <IntegrationsScene />
        </Coloured>
      </div>
    </section>
  )
}
