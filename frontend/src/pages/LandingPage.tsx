import { useEffect } from 'react'
import { ScrollRestoration, type Location } from 'react-router'

import { EnterLinks } from '../landing/EnterLinks.tsx'
import { GovernanceScene } from '../landing/GovernanceScene.tsx'
import { HeroScene } from '../landing/HeroScene.tsx'
import { HowItWorks } from '../landing/HowItWorks.tsx'
import { IntegrationsScene } from '../landing/IntegrationsScene.tsx'
import { LandingFooter } from '../landing/LandingFooter.tsx'
import { LandingHeader } from '../landing/LandingHeader.tsx'
import { StatementScene } from '../landing/StatementScene.tsx'
import { SystemMap } from '../landing/SystemMap.tsx'
import { TrustScene } from '../landing/TrustScene.tsx'
import { CopiesScene } from '../story/CopiesScene.tsx'
import { EndingScene } from '../story/EndingScene.tsx'
import { PlacesScene } from '../story/PlacesScene.tsx'
import { RiskScene } from '../story/RiskScene.tsx'
import { lazyPages } from './lazyPages.ts'

/**
 * Links to a chapter are plain anchors, which all share one history key. With the hash in it,
 * a chapter has no remembered position, so the browser's own jump is left alone.
 */
function scrollKey({ key, hash }: Location): string {
  return key + hash
}

/** What Sentinel is and how it works, for people who are not signed in. */
export function LandingPage() {
  // Signing in is the next thing most visitors do.
  useEffect(() => {
    void lazyPages.login.load().catch(() => undefined)
  }, [])

  return (
    <div className="page-area">
      <LandingHeader />
      <main id="main-content">
        <HeroScene />
        <StatementScene />
        <HowItWorks />
        <div id="features" className="landing-anchor">
          <PlacesScene />
        </div>
        <RiskScene />
        <CopiesScene />
        <GovernanceScene />
        <IntegrationsScene />
        <SystemMap />
        <TrustScene />
        <EndingScene>
          <EnterLinks lit />
        </EndingScene>
      </main>
      <LandingFooter />
      <ScrollRestoration getKey={scrollKey} />
    </div>
  )
}
