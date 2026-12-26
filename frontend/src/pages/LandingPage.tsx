import { useEffect, useState } from 'react'
import { ScrollRestoration, type Location } from 'react-router'

import { DashboardScene } from '../landing/DashboardScene.tsx'
import { FindsScene } from '../landing/FindsScene.tsx'
import { HeroScene } from '../landing/HeroScene.tsx'
import { LandingFooter } from '../landing/LandingFooter.tsx'
import { LandingHeader } from '../landing/LandingHeader.tsx'
import { ProvenScene } from '../landing/ProvenScene.tsx'
import { SourcesScene } from '../landing/SourcesScene.tsx'
import { StartScene } from '../landing/StartScene.tsx'
import { StepsScene } from '../landing/StepsScene.tsx'
import { StoryScene } from '../landing/StoryScene.tsx'
import { TryScene } from '../landing/TryScene.tsx'
import { WhyScene } from '../landing/WhyScene.tsx'
import { lazyPages } from './lazyPages.ts'

/**
 * Links to a chapter are plain anchors, which all share one history key. With the hash in it,
 * a chapter has no remembered position, so the browser's own jump is left alone.
 */
function scrollKey({ key, hash }: Location): string {
  return key + hash
}

/**
 * What Sentinel is and how it works, for people who are not signed in. It has
 * colours of its own (`data-theme`), unlike the app, which is all dark.
 */
export function LandingPage() {
  // Everything that moves by itself, all at once.
  const [paused, setPaused] = useState(false)

  // Signing in is the next thing most visitors do.
  useEffect(() => {
    void lazyPages.login.load().catch(() => undefined)
  }, [])

  return (
    <div data-theme="light" data-paused={paused} className="landing signed-out page-area text-fg">
      <LandingHeader />
      <main id="main-content">
        <HeroScene
          paused={paused}
          onPause={() => {
            setPaused(!paused)
          }}
        />
        <StoryScene />
        <FindsScene />
        <DashboardScene />
        <StepsScene />
        <WhyScene />
        <SourcesScene />
        <TryScene />
        <ProvenScene />
        <StartScene />
      </main>
      <LandingFooter />
      <ScrollRestoration getKey={scrollKey} />
    </div>
  )
}
